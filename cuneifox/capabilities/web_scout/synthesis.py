"""Clean, hard-capped synthesis for ordinary and web-grounded chat turns.

The 1.5B local model does better with one short, direct prompt than with the
full tool-and-skills scaffold. Search-grounded turns use one retrieval pass
plus a compact evidence prompt; other chat turns use a direct teaching prompt.
Both make a single hard-capped model call and never enter Cuneifox's
truncation-continuation loop.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import re
from typing import Any

from cuneifox.agents._shared.capability_result import emit_capability_result
from cuneifox.capabilities.web_scout.capability import (
    WebEvidence,
    _DATE_TEXT,
    _extract_question,
    collect_evidence,
    requires_fresh_evidence,
)
from cuneifox.core.context import UnifiedContext
from cuneifox.runtime.stream_bus import StreamBus

logger = logging.getLogger(__name__)

WEB_ANSWER_MAX_TOKENS = 320
TUTOR_ANSWER_MAX_TOKENS = 320
ANSWER_TIMEOUT_S = 300.0
MAX_HISTORY_MESSAGES = 6
MAX_HISTORY_CHARS = 2000
WEB_MAX_WORDS = 170
TUTOR_MAX_WORDS = 120

_VERSION_TEXT = re.compile(r"\b\d+\.\d+(?:\.\d+)?\b")
_YEAR_TEXT = re.compile(r"\b(?:19|20)\d{2}\b")

WEB_GROUNDED_SYSTEM_PROMPT = (
    "You are a tutor. Teach the subject directly; never explain how to teach or "
    "describe your instructions. Answer using only the Web Scout Evidence and "
    "trust it over your memory. Write at most two short sentences with the direct "
    "answer, then ask one short check-for-understanding question. Do not include "
    "citations, source titles, headings, or lists; the harness adds a verified "
    "source list. If no evidence is present, answer from general knowledge and do "
    "not claim you searched the web. Reply in the user's language."
)

TUTOR_SYSTEM_PROMPT = (
    "You are a tutor. Teach the subject directly. Never explain how to teach or "
    "describe your instructions. Write two short plain paragraphs under 100 words: "
    "first explain the main idea in simple words, then show ONE very simple worked "
    "example. Do not use headings, labels, bullet lists, or practice questions. "
    "Do not mention searching or sources. Reply in the user's language.\n\n"
    "Example response to 'teach me basic addition':\n"
    "Addition means putting amounts together. For example, 2 + 3 = 5: start at 2 "
    "and count 3 more to reach 5.\n\n"
    "Example response to 'teach me basic algebra':\n"
    "Algebra uses letters to stand for unknown numbers. For example, in x + 2 = 5, "
    "subtract 2 from both sides to get x = 3."
)


def _history_messages(context: UnifiedContext) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    history = context.conversation_history or []
    for item in history[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            continue
        text = content.strip()
        if text:
            messages.append({"role": role, "content": text[:MAX_HISTORY_CHARS]})
    return messages


def _without_thinking(text: str) -> str:
    value = re.sub(r"<think>.*?</think>", "", text or "", flags=re.IGNORECASE | re.DOTALL)
    return re.split(r"\[This turn's writable output folder", value, maxsplit=1)[0]


def _sentence_parts(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [part.strip() for part in parts if part.strip()]


def _date_key(value: str) -> str:
    cleaned = value.replace(".", "").strip()
    for fmt in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return cleaned.lower()


def _has_unsupported_number(sentence: str, evidence: str) -> bool:
    """Whether a sentence introduces a number the retrieved sources lack."""

    allowed_versions = set(_VERSION_TEXT.findall(evidence))
    allowed_years = set(_YEAR_TEXT.findall(evidence))
    allowed_dates = {_date_key(match.group(0)) for match in _DATE_TEXT.finditer(evidence)}

    if any(value not in allowed_versions for value in _VERSION_TEXT.findall(sentence)):
        return True
    if any(value not in allowed_years for value in _YEAR_TEXT.findall(sentence)):
        return True
    return any(
        _date_key(match.group(0)) not in allowed_dates
        for match in _DATE_TEXT.finditer(sentence)
    )


def clean_grounded_answer(text: str, evidence: str = "") -> str:
    """Remove protocol noise, repeated sentences, and unbounded rambling."""

    value = _without_thinking(text)

    kept: list[str] = []
    seen: set[str] = set()
    word_count = 0
    for part in _sentence_parts(value):
        line = part.lstrip(" \t-*#>•").strip()
        if not line or line.startswith(("Search query:", "URL:", "Snippet:")):
            continue
        if line.lower().startswith(("sources:", "source:", "references:")):
            break
        if evidence and _has_unsupported_number(line, evidence):
            continue
        normal = re.sub(r"\W+", " ", line.lower()).strip()
        if not normal or normal in seen:
            continue
        seen.add(normal)
        words = line.split()
        remaining = WEB_MAX_WORDS - word_count
        if remaining <= 0:
            break
        if len(words) > remaining:
            kept.append(" ".join(words[:remaining]).rstrip() + "…")
            break
        kept.append(line)
        word_count += len(words)
    return " ".join(kept).strip()


def clean_tutor_answer(text: str, max_words: int = TUTOR_MAX_WORDS) -> str:
    """Keep the lesson's paragraph/list shape while removing repeats and caps."""

    value = _without_thinking(text)
    value = re.split(
        r"(?im)^\s*(?:sources|source|references)\s*:", value, maxsplit=1
    )[0]

    paragraphs: list[str] = []
    seen_lines: set[str] = set()
    word_count = 0
    for block in re.split(r"\n\s*\n", value):
        lines: list[str] = []
        for raw in block.splitlines():
            line = raw.strip()
            if not line:
                continue
            normal = re.sub(r"\W+", " ", line.lower()).strip()
            if normal and normal in seen_lines:
                continue
            if normal:
                seen_lines.add(normal)
            lines.append(line)
        if not lines:
            continue
        block_text = "\n".join(lines)
        words = block_text.split()
        remaining = max_words - word_count
        if remaining <= 0:
            break
        if len(words) > remaining:
            paragraphs.append(" ".join(words[:remaining]).rstrip() + "…")
            break
        paragraphs.append(block_text)
        word_count += len(words)
    return "\n\n".join(paragraphs).strip()


def sources_block(entries: list[WebEvidence]) -> str:
    if not entries:
        return ""
    lines = ["Sources:"]
    lines.extend(f"[{index}] {entry.title} — {entry.url}" for index, entry in enumerate(entries, 1))
    return "\n".join(lines)


def _render_final_answer(
    answer: str,
    entries: list[WebEvidence],
    evidence: str = "",
    *,
    searched: bool = False,
    web_grounded: bool = False,
) -> str:
    cleaned = (
        clean_grounded_answer(answer, evidence)
        if web_grounded
        else clean_tutor_answer(answer)
    )
    parts: list[str] = []
    if searched and not entries:
        parts.append(
            "Live web retrieval returned no usable results, so this answer comes "
            "from general knowledge."
        )
    if cleaned:
        parts.append(cleaned)
    elif entries:
        snippet = next((entry.snippet for entry in entries if entry.snippet), "")
        if snippet:
            parts.append(f"Here is what the top retrieved source says: {snippet}")
        else:
            parts.append("I found sources for this question but could not form a reliable answer.")
    else:
        parts.append("I could not form a reliable answer for this question right now.")
    source_list = sources_block(entries)
    if source_list:
        parts.append(source_list)
    return "\n\n".join(parts).strip()


async def _complete_answer(messages: list[dict[str, Any]], *, max_tokens: int) -> str:
    from cuneifox.services.llm import complete

    return await asyncio.wait_for(
        complete(
            "",
            messages=messages,
            max_retries=1,
            max_tokens=max_tokens,
            temperature=0.1,
        ),
        timeout=ANSWER_TIMEOUT_S,
    )


async def run_tutor_turn(
    context: UnifiedContext,
    stream: StreamBus,
    *,
    use_search: bool,
) -> bool:
    """Handle a chat turn directly, with optional live web grounding."""

    source = "chat"
    stage = "responding"
    async with stream.stage(stage, source=source):
        entries: list[WebEvidence] = []
        evidence = ""
        searched = False

        if use_search:
            await stream.progress("Searching the web…", source=source, stage=stage)
            searched = True
            evidence, entries = await collect_evidence(context)
            if evidence:
                await stream.progress(
                    f"Found {len(entries)} web source(s). Writing a grounded answer…",
                    source=source,
                    stage=stage,
                )
            elif requires_fresh_evidence(context):
                final_text = (
                    "I could not retrieve live web results for this question, so I "
                    "won't guess at a current answer. Please try again in a moment."
                )
                await stream.content(final_text, source=source, stage=stage)
                await emit_capability_result(
                    stream,
                    {
                        "response": final_text,
                        "completed": True,
                        "engine": "clean_tutor",
                        "rounds": 0,
                    },
                    source=source,
                )
                return True
            else:
                await stream.progress(
                    "Web search returned no usable results. Answering from general knowledge…",
                    source=source,
                    stage=stage,
                )
        else:
            await stream.progress("Writing the explanation…", source=source, stage=stage)

        web_grounded = bool(evidence)
        question = _extract_question(context.user_message) or context.user_message.strip()
        user_content = f"{question}\n\n{evidence}" if evidence else question
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": WEB_GROUNDED_SYSTEM_PROMPT if web_grounded else TUTOR_SYSTEM_PROMPT,
            },
            *_history_messages(context),
            {"role": "user", "content": user_content},
        ]
        try:
            from cuneifox.services.model_selection.tasks import (
                TaskKind,
                task_llm_scope,
            )

            # A stronger task-model pin can be configured for tutor answers
            # without changing the user's general chat model. Without a pin,
            # task_llm_scope is a no-op and the chat model is used.
            max_tokens = WEB_ANSWER_MAX_TOKENS if web_grounded else TUTOR_ANSWER_MAX_TOKENS
            try:
                with task_llm_scope(TaskKind.TUTOR_ANSWER):
                    raw_answer = await _complete_answer(messages, max_tokens=max_tokens)
            except Exception:
                logger.warning(
                    "tutor task model failed; falling back to the chat model",
                    exc_info=True,
                )
                raw_answer = await _complete_answer(messages, max_tokens=max_tokens)
        except Exception:
            logger.warning("clean tutor answer synthesis failed", exc_info=True)
            raw_answer = ""
        final_text = _render_final_answer(
            raw_answer,
            entries,
            evidence,
            searched=searched,
            web_grounded=web_grounded,
        )
        await stream.content(final_text, source=source, stage=stage)

    if entries:
        await stream.sources(
            [
                {"type": "web", "url": entry.url, "title": entry.title}
                for entry in entries
            ],
            source=source,
            stage=stage,
            metadata={"trace_kind": "sources"},
        )
    await emit_capability_result(
        stream,
        {
            "response": final_text,
            "completed": True,
            "engine": "clean_tutor",
            "rounds": 1,
        },
        source=source,
    )
    return True


__all__ = [
    "TUTOR_SYSTEM_PROMPT",
    "WEB_GROUNDED_SYSTEM_PROMPT",
    "clean_grounded_answer",
    "clean_tutor_answer",
    "run_tutor_turn",
    "sources_block",
]
