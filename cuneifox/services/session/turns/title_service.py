"""Generated behavior slice of the unified turn runtime."""

from __future__ import annotations

import asyncio
import logging
import os
import re
from typing import TYPE_CHECKING, Any

from cuneifox.core.stream import StreamEvent, StreamEventType

from .._turn_runtime_shared import (
    _clip_text,
    _looks_like_error_payload,
    _sanitize_session_title,
    _TurnExecution,
)

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from cuneifox.services.session.protocol import SessionStoreProtocol


_LOCAL_TITLE_CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
_LOCAL_TITLE_URL = re.compile(r"https?://\S+")
_LOCAL_TITLE_CODE = re.compile(r"```.*?```", re.DOTALL)
_LOCAL_TITLE_LEAD_EN = re.compile(
    r"^(?:"
    r"(?:hi|hello|hey|yo)(?:\s+there)?|"
    r"please|kindly|pls|"
    r"can you|could you|would you|will you|"
    r"help me(?: to)? understand|help me(?: to)?|"
    r"i want to|i'd like to|i would like to|i need to|"
    r"teach me(?: about)?|tell me(?: about)?|show me|"
    r"explain|describe|walk me through|"
    r"what(?:'s| is| are| was| were)"
    r")\b[\s,;:()\-]*",
    re.IGNORECASE,
)
_LOCAL_TITLE_LEAD_CJK = re.compile(
    r"^(?:请问|请帮我|帮我|你能|可以帮我|可以|我想|我要|教我|告诉我|"
    r"解释一下|解释|什么是|如何|怎么|为什么|请)[，,。.!！?？:：、\s]*"
)
_LOCAL_TITLE_FUNCTION_WORDS = re.compile(r"\b(?:sqrt|pow|abs|round)\b", re.IGNORECASE)
# Any Unicode letter, so non-Latin openings get a headline instead of being
# mistaken for arithmetic (which must contain no letters at all).
_LOCAL_TITLE_HAS_WORD = re.compile(r"[^\W\d_]")
_LOCAL_FALLBACK_CJK_CHARS = 15
_LOCAL_FALLBACK_WORDS = 8
_LOCAL_FALLBACK_CHARS = 60


def _prepare_local_title_text(first_user: str) -> tuple[str, bool, bool]:
    """Strip code, URLs and polite/question lead-ins for local titles."""

    original = str(first_user or "").strip()
    if not original:
        return "", False, False
    had_code = bool(_LOCAL_TITLE_CODE.search(original))
    had_url = bool(_LOCAL_TITLE_URL.search(original))
    text = original
    text = _LOCAL_TITLE_CODE.sub(" ", text)
    text = _LOCAL_TITLE_URL.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    for _ in range(4):
        cleaned = _LOCAL_TITLE_LEAD_CJK.sub("", text).strip()
        cleaned = _LOCAL_TITLE_LEAD_EN.sub("", cleaned).strip()
        if cleaned == text:
            break
        text = cleaned
    text = text.strip(" \t\r\n*_`>#-")
    return text, had_code, had_url


def _local_session_title(first_user: str) -> str:
    """Derive a clean title from a short opening message without a model.

    Only concise, self-contained openings qualify. Longer or generic prompts
    return ``""`` so the normal title model still handles them, preserving the
    quality users expect on cloud models and pinned title models.
    """

    text, _, _ = _prepare_local_title_text(first_user)
    if not text:
        return ""

    if _LOCAL_TITLE_CJK.search(text):
        if len(_LOCAL_TITLE_CJK.findall(text)) < 4 or len(text) > 16:
            return ""
        return _sanitize_session_title(text)

    words = text.split()
    if len(words) < 3 or len(words) > 8:
        return ""
    if sum(1 for word in words if re.search(r"[A-Za-z]", word)) < 2:
        return ""
    title = _sanitize_session_title(text)
    if not title or len(title) > 60:
        return ""
    return title[0].upper() + title[1:]


def _local_fallback_session_title(first_user: str) -> str:
    """Deterministic headline for openings the concise gate leaves to a model.

    Local providers without a title task model skip the title call for every
    new conversation, so this returns a clean truncated headline instead of a
    bare arithmetic expression or an empty title. Cloud providers and pinned
    title task models never reach this fallback.
    """

    text, had_code, had_url = _prepare_local_title_text(first_user)
    if not text:
        if had_code:
            return "Code question"
        if had_url:
            return "Shared link"
        return "New chat"

    without_functions = _LOCAL_TITLE_FUNCTION_WORDS.sub("", text)
    if not _LOCAL_TITLE_HAS_WORD.search(without_functions) and re.search(r"\d", text):
        return "Quick calculation"
    if not _LOCAL_TITLE_HAS_WORD.search(text):
        return "New chat"

    if _LOCAL_TITLE_CJK.search(text):
        truncated = len(text) > _LOCAL_FALLBACK_CJK_CHARS
        headline = text[:_LOCAL_FALLBACK_CJK_CHARS].strip()
        title = _sanitize_session_title(headline)
        if not title:
            return "New chat"
        return f"{title}…" if truncated else title

    words = text.split()
    truncated = len(words) > _LOCAL_FALLBACK_WORDS
    headline = " ".join(words[:_LOCAL_FALLBACK_WORDS])
    if len(headline) > _LOCAL_FALLBACK_CHARS:
        headline = headline[:_LOCAL_FALLBACK_CHARS]
        if " " in headline:
            headline = headline.rsplit(" ", 1)[0]
        truncated = True
    title = _sanitize_session_title(headline)
    if not title:
        return "New chat"
    title = title[0].upper() + title[1:]
    if title == "New conversation":
        return "New chat"
    return f"{title}…" if truncated else title


def _local_first_titles_enabled() -> bool:
    try:
        from cuneifox.local.settings import local_titles_enabled

        return local_titles_enabled()
    except Exception:
        logger.debug("Local-first title setting unavailable; using local titles", exc_info=True)
        return True


def _record_title_saving() -> None:
    try:
        from cuneifox.local.metrics import record_title_bypass

        record_title_bypass()
    except Exception:
        logger.debug("Could not record local title saving", exc_info=True)


async def _store_session_title(
    service: Any,
    *,
    execution: Any,
    session_id: str,
    title: str,
) -> bool:
    try:
        await service.store.update_session_title(session_id, title)
    except Exception:
        # Not debug: the conversation keeps its placeholder title forever
        # and nothing else reports it. A silent failure here is how the
        # sidebar ends up permanently wrong.
        logger.warning(
            "Could not store generated title for session %s", session_id, exc_info=True
        )
        return False

    await service._publish_live_event(
        execution,
        StreamEvent(
            type=StreamEventType.SESSION_META,
            source="turn_runtime",
            stage="title",
            content=title,
            metadata={"title": title, "session_id": session_id},
        ),
    )
    return True


class SessionTitleService:
    if TYPE_CHECKING:
        store: SessionStoreProtocol

        async def _publish_live_event(
            self,
            execution: _TurnExecution,
            event: StreamEvent,
        ) -> dict[str, Any]: ...

    async def _maybe_generate_session_title(
        self,
        *,
        execution: _TurnExecution,
        session_id: str,
        ui_language: str,
    ) -> None:
        """Name a freshly-created session, local-first where possible.

        Runs only when the session still carries the ``New conversation``
        sentinel — once a user manually renames the chat (or this method
        has already filled in a title), it short-circuits. Local providers
        with no session-title task model (and the local-first titles toggle
        on) use the deterministic concise gate or its headline fallback, so
        every new conversation avoids the title model call. Cloud providers
        and configured title task models still run on the task model, or on
        the LLM scope already active on the calling task.
        """
        if not session_id:
            return
        session = await self.store.get_session(session_id)
        if not session:
            return
        current_title = str(session.get("title") or "").strip()
        if current_title and current_title != "New conversation":
            return

        messages = await self.store.get_messages(session_id)
        first_user = ""
        first_assistant = ""
        for m in messages:
            role = str(m.get("role") or "")
            content = str(m.get("content") or "").strip()
            if not content:
                continue
            if role == "user" and not first_user:
                first_user = content
            elif role == "assistant" and not first_assistant:
                first_assistant = content
            if first_user and first_assistant:
                break
        if not first_user or not first_assistant:
            return

        local_title = ""
        try:
            from cuneifox.services.llm.config import get_llm_config
            from cuneifox.services.model_selection.tasks import (
                TaskKind,
                task_service_configured,
            )

            if (
                str(getattr(get_llm_config(), "provider_mode", "")).lower() == "local"
                and not task_service_configured(kind=TaskKind.SESSION_TITLE)
                and _local_first_titles_enabled()
            ):
                local_title = _local_session_title(first_user) or _local_fallback_session_title(
                    first_user
                )
        except Exception:
            logger.debug("Local session title check failed", exc_info=True)
        if local_title:
            stored = await _store_session_title(
                self,
                execution=execution,
                session_id=session_id,
                title=local_title,
            )
            if stored:
                _record_title_saving()
            return

        title = ""
        try:
            from cuneifox.services.llm import stream as llm_stream

            zh = str(ui_language or "").lower().startswith("zh")
            if zh:
                sys_prompt = (
                    "你需要为一段对话生成一个简洁的标题。"
                    "直接输出标题文本，不要引号、不要 Markdown 格式、"
                    '不要末尾标点、不要 "标题：" 这类前缀。'
                    "标题控制在 4-10 个汉字以内。"
                )
                user_prompt = (
                    "请基于以下对话生成标题：\n\n"
                    f"[用户]\n{_clip_text(first_user, 800)}\n\n"
                    f"[助手]\n{_clip_text(first_assistant, 1500)}"
                )
            else:
                sys_prompt = (
                    "You generate a concise, descriptive title for a "
                    "conversation. Output only the title as plain text "
                    "— no quotes, no markdown, no trailing punctuation, "
                    'no "Title:" prefix. Keep it 4-8 words.'
                )
                user_prompt = (
                    "Generate a title for this conversation:\n\n"
                    f"[User]\n{_clip_text(first_user, 800)}\n\n"
                    f"[Assistant]\n{_clip_text(first_assistant, 1500)}"
                )

            async def _collect_title() -> str:
                if os.getenv("CUNEIFOX_CHAT_ENGINE") == "typescript-native":
                    from cuneifox.runtime.ts_engine.completion import complete_native
                    from cuneifox.runtime.ts_engine.config import compatibility_reason
                    from cuneifox.services.llm import get_llm_config

                    config = get_llm_config()
                    if not compatibility_reason(config):
                        return await complete_native(
                            config,
                            system=sys_prompt,
                            prompt=user_prompt,
                            temperature=0.3,
                            max_tokens=80,
                        )
                buf: list[str] = []
                async for c in llm_stream(
                    prompt=user_prompt,
                    system_prompt=sys_prompt,
                    temperature=0.3,
                    max_tokens=80,
                ):
                    buf.append(c)
                return "".join(buf)

            from cuneifox.services.model_selection.tasks import TaskKind, task_llm_scope

            # The scope is entered before the task is created so `wait_for`'s
            # inner task copies it; with no task model configured it is a no-op.
            with task_llm_scope(TaskKind.SESSION_TITLE):
                raw_title = await asyncio.wait_for(_collect_title(), timeout=20.0)
            if _looks_like_error_payload(raw_title):
                logger.debug("Title model streamed an error payload — falling back")
                raw_title = ""
            title = _sanitize_session_title(raw_title)
        except asyncio.TimeoutError:
            logger.debug("Title LLM call timed out — falling back")
        except Exception:
            logger.debug("Title LLM call failed", exc_info=True)

        if not title:
            # Fallback: truncate the first user message so the sidebar
            # doesn't sit on "New conversation" indefinitely when the
            # title model errors out.
            title = first_user[:50] + ("..." if len(first_user) > 50 else "")

        if not title:
            return

        await _store_session_title(
            self,
            execution=execution,
            session_id=session_id,
            title=title,
        )
