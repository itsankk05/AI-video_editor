from __future__ import annotations

import os
from pathlib import Path
from typing import List

# from dotenv import load_dotenv

# load_dotenv()
WHISPER_MODEL = "base"
AUTO_TRANSCRIBE = "true"


class Settings:
    def __init__(self) -> None:
        self.storage_root = Path(__file__).resolve().parent.parent.parent / "storage"
        self.storage_root.mkdir(parents=True, exist_ok=True)
        self.upload_root = self.storage_root / "uploads"
        self.export_root = self.storage_root / "exports"
        self.session_root = self.storage_root / "sessions"
        for path in (self.upload_root, self.export_root, self.session_root):
            path.mkdir(parents=True, exist_ok=True)
        self.allowed_origins: List[str] = [
            "http://localhost:5173",
            "http://localhost:4173",
            "http://localhost:3000",
        ]
        self.whisper_model = os.getenv(WHISPER_MODEL, "base")
        self.auto_transcribe = os.getenv(AUTO_TRANSCRIBE, "true").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }


settings = Settings()
