# Chat-Based Video Subtitle Editor

Full-stack demo that lets you upload a video, iterate on subtitle prompts orchestrated by LangGraph + Gemini, preview the results in the browser, and export a burned-in version of the clip.

## Stack

- **Backend** – FastAPI, LangGraph, LangChain (Gemini), ASS subtitle generation, and fmpeg for burning.
- **Frontend** – React + Vite + TypeScript with a live subtitle overlay.
- **Media** – Uploads stored under storage/uploads; exports under storage/exports.

## Backend setup

`ash
cd backend
py -3 -m venv .venv
.\.venv\Scripts\activate
pip install -e .
`

1. Copy the sample env file and fill in your key:
   - macOS/Linux: cp ../.env.example ../.env
   - Windows: copy ..\ .env.example ..\.env
2. Edit .env and set GOOGLE_API_KEY (and optionally GEMINI_MODEL). The backend automatically loads this file via python-dotenv.
3. Start the API server:

`ash
uvicorn app.main:app --reload --port 8000
`

Key endpoints:

- POST /api/upload – upload a source video and open a session.
- GET /api/session/{session_id} – fetch the latest subtitles, defaults, and metadata.
- POST /api/session/{session_id}/prompt – send a chat-style instruction to LangGraph.
- POST /api/session/{session_id}/export – burn the subtitles into the uploaded video.

> **Note:** fmpeg/fprobe must be installed and on your PATH for duration probing and exporting.

## Frontend setup

`ash
cd frontend
cp .env.example .env        # optional: point VITE_API_BASE at a remote backend
npm install
npm run dev
`

Open http://localhost:5173, upload a clip, iterate on prompts, tweak default styles, and export when satisfied.

## LangGraph workflow

ackend/app/services/langgraph_engine.py builds a three-node graph (compose ? llm ? parse) that:

1. Bundles the user prompt, styling defaults, history, and duration.
2. Invokes Gemini through LangChain's ChatGoogleGenerativeAI (falls back to a deterministic heuristic when no GOOGLE_API_KEY is set).
3. Validates and clamps the returned structures into SubtitleSegment models before persisting them.

## Export pipeline

ackend/app/services/exporter.py converts stored segments into an ASS subtitle script (grouping by style) and shells out to fmpeg to burn subtitles into the upload. Each export lands in storage/exports/<session_id> and is served under /media/....

## Testing & verification

- py -3 -m compileall backend/app – ensures backend modules import cleanly.
- cd frontend && npm run build – compiles the React client (Node 20.19+ recommended for Vite).

Modify LLMSubtitlePlanner if you want to experiment with other LangChain chat backends or custom guardrails.
