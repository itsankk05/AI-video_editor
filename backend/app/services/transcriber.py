from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import List, Optional

from ..models import SubtitleSegment, SubtitleStyle

try:
    import whisper
except ImportError:  # pragma: no cover - optional dependency
    whisper = None


class WhisperTranscriber:
    def __init__(self, model_name: Optional[str] = None) -> None:
        self.model_name = model_name or os.getenv("WHISPER_MODEL", "base")
        self._model = None
        self._lock = threading.Lock()

    def is_available(self) -> bool:
        return whisper is not None

    def _load_model(self):
        if self._model is None:
            if whisper is None:
                raise RuntimeError("openai-whisper is not installed")
            with self._lock:
                if self._model is None:
                    self._model = whisper.load_model(self.model_name)
        return self._model

    def transcribe(self, video_path: Path, defaults: SubtitleStyle) -> List[SubtitleSegment]:
        model = self._load_model()
        result = model.transcribe(str(video_path), verbose=False)
        segments_payload = result.get("segments", [])
        built: List[SubtitleSegment] = []
        base_style = defaults.model_dump()
        for item in segments_payload:
            text = (item.get("text") or "").strip()
            if not text:
                continue
            start = float(item.get("start", 0))
            end = float(item.get("end", start + 1))
            if end <= start:
                end = start + 0.5
            built.append(
                SubtitleSegment(
                    start=start,
                    end=end,
                    text=text,
                    style=SubtitleStyle(**base_style),
                )
            )
        return built
