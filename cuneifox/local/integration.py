"""Chat integration for local-first Cuneifox Core answers.

``try_local_answer`` runs before every AI path in the chat capability. It only
claims a turn when a locally enabled tool matches an unambiguous query and the
turn has no attachments, source grounding, side-chat isolation or action
request (file/tool/coding work). A claimed turn streams the same stage and
content events as the normal tutor plus a proper capability result, and makes
no model call.
"""

from __future__ import annotations

import logging
import re

from cuneifox.agents._shared.capability_result import emit_capability_result
from cuneifox.core.context import UnifiedContext
from cuneifox.runtime.stream_bus import StreamBus

from .metrics import record_local_answer
from .tools import LocalToolResult, match_enabled_tool

logger = logging.getLogger(__name__)

SOURCE = "chat"
STAGE = "responding"
ENGINE = "cuneifox_local"
LOCAL_FOOTER = "Answered locally by Cuneifox Core — no AI call needed."

_QUESTION_MARKER_RE = re.compile(r"\[User Question\]\s*")
_WHITESPACE_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
_ACTION_REQUEST_RE = re.compile(
    r"\b(?:run|execute|debug|code|coding|script|program|terminal|shell|notebook|"
    r"python|javascript|typescript|java|sql|html|css|create|write|save|open|edit|"
    r"delete|remove|upload|download|file|files|folder|directory|note|notes|pdf|docx|"
    r"pptx|xlsx|document|image|picture|photo|video|plot|draw|chart|graph|generate|"
    r"search|look\s+up|google|browse|explain|teach|describe|compare|summari[sz]e|"
    r"translate|prove|derive|integrate|differentiate|equation|homework|essay|quiz|"
    r"exam|attachment|attachments|knowledge\s+base|workspace)\b",
    re.IGNORECASE,
)


def _extract_question(text: str) -> str:
    """Return only the learner's own question, without injected context."""

    value = (text or "").strip()
    markers = list(_QUESTION_MARKER_RE.finditer(value))
    if markers:
        value = value[markers[-1].end() :]
    return _WHITESPACE_RE.sub(" ", value).strip()


def _eligible(context: UnifiedContext) -> bool:
    """Whether this turn may be answered locally without hijacking grounding."""

    capability = str(context.active_capability or "chat").strip().lower()
    if capability != "chat":
        return False
    if context.attachments:
        return False
    # Side chats are deliberately isolated from every auto-mounted tool.
    if context.allowed_builtin_tools == []:
        return False
    if context.metadata.get("source_index"):
        return False
    if context.sidebar_context:
        return False
    if context.knowledge_bases:
        return False
    return True


def _unambiguous_question(context: UnifiedContext) -> str:
    question = _extract_question(context.user_message)
    if not question or len(question) > 240:
        return ""
    if "\n" in question or "```" in question or _URL_RE.search(question):
        return ""
    if _ACTION_REQUEST_RE.search(question):
        return ""
    return question


def _final_text(result: LocalToolResult) -> str:
    return f"{result.output}\n\n{LOCAL_FOOTER}"


async def try_local_answer(context: UnifiedContext, stream: StreamBus) -> bool:
    """Answer locally when an enabled local tool matches; never calls an LLM."""

    if not _eligible(context):
        return False
    question = _unambiguous_question(context)
    if not question:
        return False
    try:
        result = match_enabled_tool(question)
    except Exception:
        logger.warning("Cuneifox local tool matching failed; using the AI path", exc_info=True)
        return False
    if result is None:
        return False

    final_text = _final_text(result)
    async with stream.stage(STAGE, source=SOURCE):
        await stream.progress(
            "Answering locally with Cuneifox Core…", source=SOURCE, stage=STAGE
        )
        await stream.content(final_text, source=SOURCE, stage=STAGE)
    await emit_capability_result(
        stream,
        {
            "response": final_text,
            "completed": True,
            "engine": ENGINE,
            "local_tool": result.tool_id,
            "rounds": 0,
            "metadata": {
                "local": True,
                "ai_calls": 0,
                "tool": result.tool_id,
            },
        },
        source=SOURCE,
    )
    record_local_answer(result.tool_id)
    return True


__all__ = ["LOCAL_FOOTER", "try_local_answer"]
