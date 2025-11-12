from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, StateGraph
from typing_extensions import TypedDict

from ..models import (
    EditingSession,
    SubtitleSegment,
    SubtitleStyle,
    SubtitleStylePatch,
    SubtitleUpdate,
)

try:
    from langchain_google_genai import ChatGoogleGenerativeAI
except ImportError:  # pragma: no cover - optional dependency
    ChatGoogleGenerativeAI = None


MAX_SUBTITLE_CONTEXT = 60
COLOR_KEYWORDS = {
    "red": "#FF2D2D",
    "blue": "#3B82F6",
    "green": "#22C55E",
    "yellow": "#FACC15",
    "white": "#FFFFFF",
    "black": "#000000",
    "pink": "#EC4899",
    "orange": "#FB923C",
}
POSITION_KEYWORDS = {
    "top": "top",
    "upper": "top",
    "middle": "middle",
    "center": "middle",
    "bottom": "bottom",
    "lower": "bottom",
}
FONT_KEYWORDS = {
    "serif": "Times New Roman",
    "handwritten": "Comic Sans MS",
    "mono": "Courier New",
    "bold": "Impact",
    "modern": "Montserrat",
}


@dataclass
class PlanResult:
    message: str
    updates: List[SubtitleUpdate]
    raw_response: str


class SubtitleState(TypedDict, total=False):
    prompt: str
    defaults: Dict[str, Any]
    context: Dict[str, Any]
    subtitles: str
    prompt_inputs: Dict[str, Any]
    raw_response: str
    updates: List[SubtitleUpdate]
    message: str


class LLMSubtitlePlanner:
    def __init__(self, model_name: Optional[str] = None, temperature: float = 0.2) -> None:
        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are an expert subtitle editor. Update only the subtitles provided. "
                    "Never hallucinate new timings beyond the supplied IDs. Respond strictly in JSON.",
                ),
                (
                    "human",
                    "Session defaults: {defaults}\n"
                    "Recent context: {context}\n"
                    "Video duration (seconds): {duration}\n"
                    "Existing subtitles (JSON list of {{'id','start','end','text','style'}}): {subtitles}\n"
                    "User request: {prompt}\n\n"
                    "Return JSON shaped as {{'message': str, 'updates': ["
                    "{{'id': str, 'text': optional str, 'start': optional float, 'end': optional float, "
                    "'style': {{optional style overrides matching defaults schema}}}} ]}}.",
                ),
            ]
        )
        api_key = os.getenv("GOOGLE_API_KEY")
        model = model_name or os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        self.llm: Optional["ChatGoogleGenerativeAI"] = None
        if api_key and ChatGoogleGenerativeAI:
            self.llm = ChatGoogleGenerativeAI(model=model, temperature=temperature, api_key=api_key)
        builder = StateGraph(SubtitleState)
        builder.add_node("compose", self._compose)
        builder.add_node("llm", self._call_llm)
        builder.add_node("parse", self._parse)
        builder.set_entry_point("compose")
        builder.add_edge("compose", "llm")
        builder.add_edge("llm", "parse")
        builder.add_edge("parse", END)
        self.graph = builder.compile()

    def plan(self, prompt: str, session: EditingSession) -> PlanResult:
        if not session.subtitles:
            return PlanResult(message="No subtitles available to edit yet", updates=[], raw_response="")
        context = {
            "history": [
                {"prompt": item.prompt, "response": item.response} for item in session.history[-5:]
            ],
            "duration": session.duration,
            "subtitle_count": len(session.subtitles),
        }
        subtitles_context = self._subtitle_context(session)
        if self.llm is None:
            updates = self._fallback_updates(prompt, session)
            message = "Applied heuristic style updates" if updates else "No actionable changes detected"
            return PlanResult(message=message, updates=updates, raw_response="")
        result_state = self.graph.invoke(
            {
                "prompt": prompt,
                "defaults": session.defaults.model_dump(),
                "context": context,
                "subtitles": json.dumps(subtitles_context, ensure_ascii=False),
            }
        )
        base_message = result_state.get("message", "Applied subtitle updates")
        updates = result_state.get("updates", [])
        raw_response = result_state.get("raw_response", "")
        if not updates:
            heuristic_updates = self._fallback_updates(prompt, session)
            if heuristic_updates:
                return PlanResult(
                    message="Applied heuristic style updates",
                    updates=heuristic_updates,
                    raw_response=raw_response,
                )
            return PlanResult(message=base_message, updates=[], raw_response=raw_response)
        return PlanResult(message=base_message, updates=updates, raw_response=raw_response)

    def _compose(self, state: SubtitleState) -> SubtitleState:
        ctx = state.get("context", {})
        state["prompt_inputs"] = {
            "defaults": state.get("defaults", {}),
            "context": ctx,
            "duration": ctx.get("duration"),
            "prompt": state["prompt"],
            "subtitles": state.get("subtitles", "[]"),
        }
        return state

    def _call_llm(self, state: SubtitleState) -> SubtitleState:
        payload = state.get("prompt_inputs", {})
        if self.llm is None:
            state["raw_response"] = json.dumps({"message": "LLM unavailable", "updates": []})
            return state
        messages = self.prompt.format_messages(**payload)
        response = self.llm.invoke(messages)
        content = response.content if isinstance(response.content, str) else json.dumps(response.content)
        state["raw_response"] = content
        return state

    def _parse(self, state: SubtitleState) -> SubtitleState:
        payload = self._safe_json(state.get("raw_response", ""))
        session_context = state.get("context", {})
        duration = session_context.get("duration")
        updates_payload = payload.get("updates", [])
        updates: List[SubtitleUpdate] = []
        for raw_update in updates_payload:
            update = self._coerce_update(raw_update, duration)
            if update:
                updates.append(update)
        state["updates"] = updates
        state["message"] = payload.get("message", "Applied subtitle updates")
        return state

    def _safe_json(self, raw: str) -> Dict[str, Any]:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return self._regex_extract(raw)

    def _regex_extract(self, raw: str) -> Dict[str, Any]:
        match = re.search(r"\{.*\}", raw, re.S)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return {"message": raw.strip(), "updates": []}

    def _coerce_update(self, raw_update: Dict[str, Any], duration: Optional[float]) -> Optional[SubtitleUpdate]:
        identifier = str(raw_update.get("id", "")).strip()
        if not identifier:
            return None
        text = raw_update.get("text")
        start = self._maybe_float(raw_update.get("start"))
        end = self._maybe_float(raw_update.get("end"))
        if start is not None or end is not None:
            start, end = self._clamp_bounds(start, end, duration)
        style_patch = None
        style_payload = raw_update.get("style")
        if isinstance(style_payload, dict) and style_payload:
            style_patch = SubtitleStylePatch(**style_payload)
        return SubtitleUpdate(id=identifier, text=text, start=start, end=end, style=style_patch)

    def _maybe_float(self, value: Any) -> Optional[float]:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _clamp_bounds(
        self, start: Optional[float], end: Optional[float], duration: Optional[float]
    ) -> tuple[Optional[float], Optional[float]]:
        if start is None and end is None:
            return None, None
        if start is not None and end is not None and end <= start:
            end = start + 0.3
        if duration is not None:
            if start is not None:
                start = max(0.0, min(start, duration))
            if end is not None:
                floor = start + 0.2 if start is not None else 0.2
                end = max(floor, min(end, duration))
        return start, end

    def _subtitle_context(self, session: EditingSession) -> List[Dict[str, Any]]:
        subset = session.subtitles[:MAX_SUBTITLE_CONTEXT]
        payload = []
        for segment in subset:
            payload.append(
                {
                    "id": segment.id,
                    "start": round(segment.start, 3),
                    "end": round(segment.end, 3),
                    "text": segment.text,
                    "style": segment.style.model_dump(),
                }
            )
        return payload

    def _fallback_updates(self, prompt: str, session: EditingSession) -> List[SubtitleUpdate]:
        prompt_lower = prompt.lower()
        style_changes: Dict[str, Any] = {}

        explicit_size = self._extract_explicit_size(prompt)
        if explicit_size is not None:
            style_changes["size"] = explicit_size
        else:
            if any(term in prompt_lower for term in ["bigger", "larger", "increase", "huge"]):
                style_changes["size"] = min(120, session.defaults.size + 6)
            if any(term in prompt_lower for term in ["smaller", "tiny", "decrease"]):
                style_changes["size"] = max(12, session.defaults.size - 6)

        explicit_font = self._extract_font(prompt)
        if explicit_font:
            style_changes["font"] = explicit_font
        else:
            for keyword, font in FONT_KEYWORDS.items():
                if keyword in prompt_lower:
                    style_changes["font"] = font

        explicit_position = self._extract_position(prompt_lower)
        if explicit_position:
            style_changes["position"] = explicit_position
        else:
            for keyword, position in POSITION_KEYWORDS.items():
                if keyword in prompt_lower:
                    style_changes["position"] = position

        color = self._extract_color(prompt_lower)
        if color:
            style_changes["color"] = color

        updates: List[SubtitleUpdate] = []
        if style_changes:
            patch = SubtitleStylePatch(**style_changes)
            for segment in session.subtitles:
                updates.append(SubtitleUpdate(id=segment.id, style=patch))
        return updates

    def _extract_color(self, prompt_lower: str) -> Optional[str]:
        for keyword, color in COLOR_KEYWORDS.items():
            if keyword in prompt_lower:
                return color
        match = re.search(r"#(?:[0-9a-f]{6})", prompt_lower)
        if match:
            return match.group().upper()
        return None

    def _extract_position(self, prompt_lower: str) -> Optional[str]:
        match = re.search(r"(top|upper|bottom|lower|middle|center)\s+(?:of\s+)?the?\s+screen", prompt_lower)
        if match:
            term = match.group(1)
            return POSITION_KEYWORDS.get(term, term if term in {"top", "middle", "bottom"} else None)
        return None

    def _extract_font(self, prompt: str) -> Optional[str]:
        font_match = re.search(r"font(?: family)?(?: to)?\s+['\"]?([A-Za-z0-9 _-]{2,30})['\"]?", prompt, re.I)
        if font_match:
            return font_match.group(1).strip()
        quoted = re.search(r"['\"]([A-Za-z0-9 _-]{2,30})['\"]\s+font", prompt, re.I)
        if quoted:
            return quoted.group(1).strip()
        return None

    def _extract_explicit_size(self, prompt: str) -> Optional[int]:
        size_match = re.search(r"(?:size|font size|text size)\s*(?:to|=)?\s*(\d{2,3})", prompt, re.I)
        if not size_match:
            size_match = re.search(r"(\d{2,3})\s?(?:px|pt)", prompt, re.I)
        if size_match:
            value = int(size_match.group(1))
            return max(12, min(120, value))
        return None
