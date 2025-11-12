from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

from ..models import EditingSession, HistoryEntry, SubtitleSegment, SubtitleStyle, SubtitleStylePatch, SubtitleUpdate


class SessionStore:
    def __init__(self, storage_root: Path) -> None:
        self.storage_root = Path(storage_root)
        self.sessions_root = self.storage_root / "sessions"
        self.sessions_root.mkdir(parents=True, exist_ok=True)
        self.sessions_file = self.sessions_root / "sessions.json"
        self._lock = threading.Lock()
        self._sessions: Dict[str, EditingSession] = {}
        self._load()

    def _load(self) -> None:
        if not self.sessions_file.exists():
            return
        raw = json.loads(self.sessions_file.read_text(encoding="utf-8"))
        for data in raw:
            session = EditingSession(**data)
            self._sessions[session.id] = session

    def _persist(self) -> None:
        with self._lock:
            payload = [session.model_dump() for session in self._sessions.values()]
            self.sessions_file.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    def create_session(
        self, video_path: Path, original_filename: str, duration: Optional[float] = None, session_id: Optional[str] = None
    ) -> EditingSession:
        session_id = session_id or uuid4().hex
        session = EditingSession(
            id=session_id,
            video_path=str(video_path),
            video_filename=original_filename,
            duration=duration,
        )
        self._sessions[session_id] = session
        self._persist()
        return session

    def get(self, session_id: str) -> Optional[EditingSession]:
        return self._sessions.get(session_id)

    def update(self, session: EditingSession) -> EditingSession:
        session.updated_at = datetime.utcnow()
        self._sessions[session.id] = session
        self._persist()
        return session

    def append_edits(self, session_id: str, segments: List[SubtitleSegment], prompt: str, response: str) -> EditingSession:
        session = self._sessions[session_id]
        session.subtitles.extend(segments)
        session.history.append(HistoryEntry(prompt=prompt, response=response, segments=segments))
        session.updated_at = datetime.utcnow()
        self._sessions[session_id] = session
        self._persist()
        return session

    def apply_updates(self, session_id: str, updates: List[SubtitleUpdate], prompt: str, response: str) -> EditingSession:
        session = self._sessions[session_id]
        id_map = {segment.id: segment for segment in session.subtitles}
        applied: List[SubtitleUpdate] = []
        for update in updates:
            segment = id_map.get(update.id)
            if not segment:
                continue
            if update.text is not None:
                segment.text = update.text
            if update.start is not None:
                segment.start = update.start
            if update.end is not None:
                segment.end = update.end
            if update.style is not None:
                segment.style = self._apply_style_patch(segment.style, update.style)
            applied.append(update)
        if applied:
            session.updated_at = datetime.utcnow()
            session.history.append(HistoryEntry(prompt=prompt, response=response, updates=applied))
            self._sessions[session_id] = session
            self._persist()
        return session

    @staticmethod
    def _apply_style_patch(style: SubtitleStyle, patch: SubtitleStylePatch) -> SubtitleStyle:
        payload = style.model_dump()
        patch_data = patch.model_dump(exclude_none=True)
        payload.update(patch_data)
        return SubtitleStyle(**payload)

    def update_defaults(self, session_id: str, defaults: SubtitleStyle) -> EditingSession:
        session = self._sessions[session_id]
        session.defaults = defaults
        session.updated_at = datetime.utcnow()
        self._sessions[session_id] = session
        self._persist()
        return session

    def media_url(self, session: EditingSession) -> str:
        abs_path = Path(session.video_path)
        try:
            relative = abs_path.relative_to(self.storage_root)
        except ValueError:
            relative = abs_path
        return f"/media/{relative.as_posix()}"
