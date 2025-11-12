# Chat-Based Video Subtitle Editor

Upload a clip, let Whisper generate the initial transcript, iterate on styling/text tweaks with LangGraph + Gemini, and export a burned-in result—all in one FastAPI + React stack.

## Stack

- **Backend** – FastAPI, LangGraph (Gemini via LangChain), Whisper transcription, ASS subtitle generation, and fmpeg for export. LangGraph prompts modify the existing subtitles rather than inventing new ones.
- **Frontend** – React + Vite + TypeScript with a live subtitle overlay on the <video> element.
- **Storage** – Uploaded videos under storage/uploads, rendered exports under storage/exports.

## Backend setup

1. Copy the env template and edit it:
   - macOS/Linux: cp .env.example .env
   - Windows (PowerShell): Copy-Item .env.example .env
   - Set GOOGLE_API_KEY / GEMINI_MODEL for LangGraph and optionally tweak WHISPER_MODEL + AUTO_TRANSCRIBE for local Whisper.
2. Create a virtual environment, install deps, and run the API:

`ash
cd backend
py -3 -m venv .venv
.\.venv\Scripts\activate
pip install -e .  # or: pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
`

Key endpoints:
- POST /api/upload – upload a video and open a session (auto-seeds subtitles when Whisper is enabled).
- GET /api/session/{session_id} – fetch current subtitles, defaults, and metadata.
- POST /api/session/{session_id}/prompt – send a chat instruction to LangGraph to edit existing subtitles.
- POST /api/session/{session_id}/export – burn the accumulated subtitles into the uploaded video.

> **Prerequisite:** Install fmpeg/fprobe and ensure they're on your PATH for duration probing and export rendering.

## Frontend setup

`ash
cd frontend
cp .env.example .env        # optional: change VITE_API_BASE to a remote backend
npm install
npm run dev
`

Visit http://localhost:5173, upload a clip, iterate on prompts, adjust default styles, and export when happy.

## LangGraph workflow

ackend/app/services/langgraph_engine.py defines a compose → llm → parse graph: it bundles prompt + context + the current subtitle list, calls Gemini via LangChain's ChatGoogleGenerativeAI (falling back to deterministic heuristics when GOOGLE_API_KEY is unset), and emits targeted updates (id, 	ext, style, timings) that mutate the existing subtitles instead of creating new ones.

## Automatic transcription

Per [DigitalOcean's tutorial](https://www.digitalocean.com/community/tutorials/how-to-generate-and-add-subtitles-to-videos-using-python-openai-whisper-and-ffmpeg), uploads can be auto-transcribed locally using OpenAI Whisper. Configure via .env:

- AUTO_TRANSCRIBE=true|false (default 	rue)
- WHISPER_MODEL=base|small|medium|large|…

When enabled, the initial Whisper segments seed the session's subtitles/history before you refine them with LangGraph prompts.

## Export pipeline

ackend/app/services/exporter.py converts stored segments into an ASS subtitle script (grouped by style) and shells out to fmpeg to burn subtitles into the uploaded source. Exports land in storage/exports/<session_id> and are exposed via /media/... for download.

## Testing & verification

- py -3 -m compileall backend/app – compile-time check that backend modules import cleanly.
- cd frontend && npm run build – TypeScript build for the React client (Node 20.19+ recommended for Vite).

Tweak LLMSubtitlePlanner and the Whisper transcriber if you want to experiment with different LLMs or transcription strategies.
