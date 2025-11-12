from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class SubtitleStyle(BaseModel):
    font: str = "Arial"
    size: int = Field(default=42, ge=12, le=120)
    color: str = "#FFFFFF"
    outline_color: str = "#000000"
    position: Literal["top", "middle", "bottom"] = "bottom"

    @field_validator("color", "outline_color", mode="before")
    @classmethod
    def _validate_hex(cls, value: str, info) -> str:
        default = "#FFFFFF" if info.field_name == "color" else "#000000"
        if not value:
            return default
        value = value.strip().upper()
        if not value.startswith("#"):
            value = f"#{value}"
        if len(value) != 7:
            raise ValueError("Color must be in #RRGGBB format")
        return value

    def normalized_hex(self) -> "SubtitleStyle":
        return SubtitleStyle(
            font=self.font,
            size=self.size,
            color=self.color,
            outline_color=self.outline_color,
            position=self.position,
        )


class SubtitleStylePatch(BaseModel):
    font: Optional[str] = None
    size: Optional[int] = Field(default=None, ge=12, le=120)
    color: Optional[str] = None
    outline_color: Optional[str] = None
    position: Optional[Literal["top", "middle", "bottom"]] = None

    @field_validator("color", "outline_color", mode="before")
    @classmethod
    def _validate_hex(cls, value: Optional[str], info) -> Optional[str]:
        if value is None:
            return None
        value = value.strip().upper()
        if not value.startswith("#"):
            value = f"#{value}"
        if len(value) != 7:
            raise ValueError("Color must be in #RRGGBB format")
        return value


class SubtitleSegment(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    start: float = Field(..., ge=0)
    end: float = Field(..., gt=0)
    text: str
    style: SubtitleStyle = Field(default_factory=SubtitleStyle)

    @field_validator("end")
    @classmethod
    def end_must_be_after_start(cls, v: float, info):
        start = info.data.get("start", 0)
        if v <= start:
            raise ValueError("end must be greater than start")
        return v


class SubtitleUpdate(BaseModel):
    id: str
    text: Optional[str] = None
    start: Optional[float] = Field(default=None, ge=0)
    end: Optional[float] = Field(default=None, gt=0)
    style: Optional[SubtitleStylePatch] = None


class HistoryEntry(BaseModel):
    prompt: str
    response: str
    segments: List[SubtitleSegment] = Field(default_factory=list)
    updates: List[SubtitleUpdate] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class EditingSession(BaseModel):
    id: str
    video_path: str
    video_filename: str
    subtitles: List[SubtitleSegment] = Field(default_factory=list)
    history: List[HistoryEntry] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    defaults: SubtitleStyle = Field(default_factory=SubtitleStyle)
    duration: Optional[float] = None


class PromptPayload(BaseModel):
    prompt: str
    overrides: Optional[SubtitleStyle] = None


class PromptResponse(BaseModel):
    message: str
    updates: List[SubtitleUpdate]
    subtitles: List[SubtitleSegment]


class UploadResponse(BaseModel):
    session_id: str
    video_url: str


class SessionSnapshot(BaseModel):
    session: EditingSession
    video_url: str


class ExportResponse(BaseModel):
    download_url: str
    filename: str
