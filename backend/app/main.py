from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import List
from uuid import uuid4

import aiofiles
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .config import settings
from .models import ExportResponse, PromptPayload, PromptResponse, SessionSnapshot, SubtitleSegment, SubtitleStyle, UploadResponse
from .services.exporter import burn_subtitles
from .services.langgraph_engine import LLMSubtitlePlanner
from .services.media import probe_duration
from .services.session_store import SessionStore
from .services.transcriber import WhisperTranscriber

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}

app = FastAPI(title="Chat Subtitle Video Editor", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/media", StaticFiles(directory=settings.storage_root), name="media")

session_store = SessionStore(settings.storage_root)
subtitle_planner = LLMSubtitlePlanner()
transcriber = WhisperTranscriber(settings.whisper_model)
logger = logging.getLogger(__name__)


async def _save_upload(upload: UploadFile, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    async with aiofiles.open(destination, "wb") as buffer:
        while chunk := await upload.read(1024 * 1024):
            await buffer.write(chunk)
    await upload.seek(0)


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.post("/api/upload", response_model=UploadResponse)
async def upload_video(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    suffix = Path(file.filename).suffix.lower() or ".mp4"
    if suffix not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix}")
    session_id = uuid4().hex
    destination_dir = settings.upload_root / session_id
    destination_dir.mkdir(parents=True, exist_ok=True)
    sanitized_name = Path(file.filename).name
    destination = destination_dir / sanitized_name
    await _save_upload(file, destination)
    duration = await asyncio.to_thread(probe_duration, destination)
    session = session_store.create_session(destination, sanitized_name, duration, session_id=session_id)
    if settings.auto_transcribe and transcriber.is_available():
        try:
            segments = await run_in_threadpool(transcriber.transcribe, destination, session.defaults)
            if segments:
                session = session_store.append_edits(
                    session.id,
                    segments,
                    prompt="[auto-transcribe]",
                    response=f"Generated {len(segments)} subtitles via Whisper",
                )
        except Exception as exc:  # pragma: no cover - best-effort transcription
            logger.exception("Automatic transcription failed for session %s: %s", session.id, exc)
    elif settings.auto_transcribe:
        logger.warning("AUTO_TRANSCRIBE is enabled but openai-whisper is unavailable")
    return UploadResponse(session_id=session.id, video_url=session_store.media_url(session))


@app.get("/api/session/{session_id}", response_model=SessionSnapshot)
def read_session(session_id: str) -> SessionSnapshot:
    session = session_store.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionSnapshot(session=session, video_url=session_store.media_url(session))


@app.post("/api/session/{session_id}/prompt", response_model=PromptResponse)
def apply_prompt(session_id: str, payload: PromptPayload) -> PromptResponse:
    session = session_store.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if not session.subtitles:
        raise HTTPException(status_code=400, detail="No subtitles available to edit yet")
    if payload.overrides:
        session = session_store.update_defaults(session_id, payload.overrides)
    result = subtitle_planner.plan(payload.prompt, session)
    if not result.updates:
        raise HTTPException(status_code=400, detail="Prompt did not produce any subtitle updates")
    session = session_store.apply_updates(session_id, result.updates, payload.prompt, result.message)
    return PromptResponse(message=result.message, updates=result.updates, subtitles=session.subtitles)


@app.post("/api/session/{session_id}/export", response_model=ExportResponse)
async def export_video(session_id: str) -> ExportResponse:
    session = session_store.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if not session.subtitles:
        raise HTTPException(status_code=400, detail="No subtitles to export")
    export_dir = settings.export_root / session_id
    export_path = await run_in_threadpool(burn_subtitles, Path(session.video_path), session.subtitles, export_dir)
    try:
        relative = export_path.relative_to(settings.storage_root)
    except ValueError:
        relative = export_path
    download_url = f"/media/{relative.as_posix()}"
    return ExportResponse(download_url=download_url, filename=export_path.name)


@app.get("/api/session/{session_id}/export/{filename}")
async def download_export(session_id: str, filename: str) -> FileResponse:
    export_path = settings.export_root / session_id / filename
    if not export_path.exists():
        raise HTTPException(status_code=404, detail="Export not found")
    return FileResponse(export_path)
