"""Deep Question Capability.

Routes one user turn through the right quiz-generation path:

* followup — single-call ``FollowupAgent`` reply about one prior question.
* custom mode — local models use the fast JSON quiz writer; other models use
  the ``QuestionPipeline`` (explore → plan → per-question loop).
* mimic mode  — same pipeline, but PDF parsing produces the templates
  and ``templates_override`` skips explore + plan.
"""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path
import re
import tempfile
from typing import Any

from cuneifox.agents._shared.capability_result import emit_capability_result
from cuneifox.core.capability_protocol import TurnCapability
from cuneifox.core.context import Attachment, UnifiedContext
from cuneifox.core.trace import merge_trace_metadata
from cuneifox.i18n import StatusI18n
from cuneifox.runtime.agentic.usage import UsageTracker
from cuneifox.runtime.bootstrap.builtin_capabilities import builtin_capability_manifest
from cuneifox.runtime.stream_bus import StreamBus


_GENERIC_QUIZ_REQUEST = re.compile(
    r"^(?:(?:please|kindly|can you|could you|would you|will you|now)\s+)*"
    r"(?:"
    r"(?:quiz|test|practice|question)\s+me(?:\s+(?:on|about)\s+(?:this|that|it|the material|the topic|our conversation|the last lesson|what we (?:just )?(?:discussed|learned)))?"
    r"|(?:make|create|generate|do|give|start|begin)(?:\s+me)?(?:\s+a|\s+the)?\s+(?:quiz|questions?|practice)(?:\s+(?:on|about)\s+(?:this|that|it|the material|the topic|our conversation|the last lesson|what we (?:just )?(?:discussed|learned)))?"
    r"|(?:ask|give)\s+me\s+(?:some\s+|a\s+)?questions?(?:\s+(?:on|about)\s+(?:this|that|it|the material|the topic|our conversation|the last lesson|what we (?:just )?(?:discussed|learned)))?"
    r"|quiz|test|practice|start|generate|begin"
    r")(?:\s+pl[sz])?[\s.!?]*$",
    re.IGNORECASE,
)
_GENERIC_QUIZ_ZH = frozenset(
    {
        "考考我",
        "考我",
        "测测我",
        "测试我",
        "测验我",
        "出题",
        "出题吧",
        "生成题目",
        "生成测验",
        "开始",
        "开始生成",
        "开始出题",
        "开始测验",
        "来一套题",
        "给我出题",
        "来道题",
    }
)
_QUIZ_CONTEXT_LIMIT = 1400
_ERROR_CONTEXT_RE = re.compile(
    r"(?i)quiz planning produced no usable|runtimeerror:\s*quiz planning produced|^\s*⚠"
)
_QUIZ_REFERENCE_KEYS = (
    "notebook_references",
    "history_references",
    "partner_group_references",
    "question_notebook_references",
    "book_references",
    "reading_references",
    "memory_references",
)


def _clean_quiz_context(text: str) -> str:
    """Keep visible conversation text, without scratchpads or workspace footers."""

    value = re.sub(
        r"<think>.*?</think>",
        "",
        str(text or ""),
        flags=re.IGNORECASE | re.DOTALL,
    )
    value = re.split(r"\[This turn's writable output folder", value, maxsplit=1)[0]
    return re.sub(r"\s+", " ", value).strip()


def _is_quiz_error_context(text: str) -> bool:
    return bool(_ERROR_CONTEXT_RE.search(str(text or "")))


def _is_generic_quiz_request(text: str) -> bool:
    """Whether the prompt is just an instruction to start a quiz.

    ``quiz me`` and ``make a quiz`` name no subject. Treating them as the topic
    leaves the planner with nothing to plan. A request with a subject
    (``quiz me on limits``) is left alone.
    """

    value = re.sub(r"\s+", " ", str(text or "")).strip()
    if not value:
        return False
    compact = re.sub(r"[\s。.!?,，?]+", "", value)
    if compact in _GENERIC_QUIZ_ZH:
        return True
    return bool(_GENERIC_QUIZ_REQUEST.match(value))


def _filter_quiz_history(text: str) -> str:
    """Remove earlier planner errors from the context sent to a new attempt."""

    value = str(text or "")
    if not value.strip():
        return value
    blocks = re.split(r"\n\s*\n", value)
    return "\n\n".join(
        block for block in blocks if not _is_quiz_error_context(block)
    ).strip()


def _recent_quiz_parts(
    context: UnifiedContext, history_context: str
) -> tuple[str, str]:
    """Return (recent source material, short headline) for a vague quiz prompt."""

    latest_assistant = ""
    latest_user = ""
    history = list(context.conversation_history or [])
    for item in reversed(history[-16:]):
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        if role not in {"assistant", "user"}:
            continue
        content = _clean_quiz_context(str(item.get("content") or ""))
        if not content or _is_quiz_error_context(content):
            continue
        if role == "assistant":
            if not latest_assistant and len(content) >= 24:
                latest_assistant = content
        elif (
            not latest_user
            and not _is_generic_quiz_request(content)
            and len(content) >= 16
        ):
            latest_user = content
        if latest_assistant and latest_user:
            break

    if not latest_assistant and not latest_user:
        fallback = _clean_quiz_context(
            _filter_quiz_history(history_context)
        )
        if fallback:
            latest_assistant = fallback[-900:]

    parts: list[str] = []
    if latest_assistant:
        parts.append(f"Recent lesson:\n{latest_assistant[:900]}")
    if latest_user:
        parts.append(f"Earlier user request:\n{latest_user[:350]}")
    if not parts:
        return "", ""
    material = "\n\n".join(parts)[:_QUIZ_CONTEXT_LIMIT].rstrip()
    source = latest_assistant or latest_user
    headline = re.split(r"(?<=[.!?])\s+", source, maxsplit=1)[0].strip()[:180]
    return material, headline


def _recent_quiz_context(context: UnifiedContext, history_context: str) -> str:
    """Wrap recent material as a topic string for the original quiz pipeline."""

    material, _headline = _recent_quiz_parts(context, history_context)
    if not material:
        return ""
    return (
        "Quiz on the material from our recent conversation. "
        "Use the following material as the quiz subject:\n\n"
        + material
    )


def _should_use_fast_quiz(context: UnifiedContext, llm_config: Any) -> bool:
    """Local CPU models cannot drive the exploration agent loop reliably.

    Use the fast JSON quiz writer for plain custom-mode requests. Keep the full
    pipeline for cloud models and for turns with attached sources or references
    that must be honoured.
    """

    provider_mode = str(getattr(llm_config, "provider_mode", "") or "").lower()
    if provider_mode != "local":
        return False
    if context.attachments or context.knowledge_bases or context.source_manifest:
        return False
    metadata = context.metadata or {}
    return not any(metadata.get(key) for key in _QUIZ_REFERENCE_KEYS)


def _build_fast_quiz_payload(
    generated: dict[str, Any],
    *,
    requested: int,
    difficulty: str,
    fallback_title: str,
) -> dict[str, Any]:
    """Shape generated questions like the terminal envelope QuizViewer reads."""

    questions = [
        question
        for question in (generated.get("questions") or [])
        if isinstance(question, dict)
    ]
    title = str(generated.get("title") or fallback_title or "Quiz").strip()
    results: list[dict[str, Any]] = []
    templates: list[dict[str, Any]] = []
    for index, question in enumerate(questions, start=1):
        question_id = str(question.get("question_id") or f"q_{index}")
        question_type = str(question.get("question_type") or "short_answer")
        item_difficulty = str(question.get("difficulty") or difficulty or "medium")
        qa_pair = {
            "question_id": question_id,
            "question": str(question.get("question") or ""),
            "question_type": question_type,
            "options": question.get("options"),
            "correct_answer": str(question.get("correct_answer") or ""),
            "explanation": str(question.get("explanation") or ""),
            "difficulty": item_difficulty,
            "concentration": title,
        }
        results.append({"qa_pair": qa_pair, "metadata": {}})
        templates.append(
            {
                "question_id": question_id,
                "topic": title,
                "question_type": question_type,
                "difficulty": item_difficulty,
                "source": "custom",
                "reference_question": None,
                "reference_answer": None,
            }
        )
    notice = str(generated.get("notice") or "").strip()
    response = f"{title}\n\n{notice}" if notice else title
    return {
        "response": response,
        "mode": "custom",
        "notice": notice,
        "summary": {
            "success": bool(results),
            "source": "topic",
            "requested": requested,
            "template_count": len(results),
            "completed": len(results),
            "failed": max(0, requested - len(results)),
            "templates": templates,
            "results": results,
            "analysis": "Generated by the fast local quiz writer.",
        },
    }


class DeepQuestionCapability(TurnCapability):
    manifest = builtin_capability_manifest("deep_question")

    async def run(self, context: UnifiedContext, stream: StreamBus) -> None:
        from cuneifox.services.llm.config import get_llm_config

        llm_config = get_llm_config()
        kb_name = context.knowledge_bases[0] if context.knowledge_bases else None
        turn_id = str(context.metadata.get("turn_id", "") or context.session_id or "deep-question")
        i18n = StatusI18n(self.name, context.status_language, module="question")

        overrides = context.config_overrides
        mode = str(overrides.get("mode", "custom") or "custom").strip().lower()
        topic = str(overrides.get("topic") or context.user_message or "").strip()
        # Validate user-fixable input before allocating a workspace or invoking
        # any provider/parser.  This keeps an empty custom request from
        # surfacing a low-level filesystem error such as ``Operation not
        # permitted``.
        if mode == "custom" and not topic:
            await stream.error(
                i18n.t(
                    "topic_required",
                    "Please provide a topic before generating questions.",
                ),
                source=self.name,
                metadata={"code": "topic_required", "retryable": True},
            )
            return
        runtime_workspace = context.runtime.workspace
        if runtime_workspace is not None:
            output_dir = Path(runtime_workspace.output_dir) / "question_generation"
            output_dir.mkdir(parents=True, exist_ok=True)
        else:
            # Direct legacy callers that do not construct a TurnRuntimeContext
            # retain their historical storage path.
            from cuneifox.services.path_service import get_path_service

            output_dir = get_path_service().get_task_workspace("deep_question", turn_id)
        followup_question_context = context.metadata.get("question_followup_context", {}) or {}
        if isinstance(followup_question_context, dict) and followup_question_context.get(
            "question"
        ):
            from cuneifox.agents.question.agents.followup_agent import FollowupAgent

            usage = UsageTracker(model=getattr(llm_config, "model", None))
            agent = FollowupAgent(
                language=context.language,
                api_key=llm_config.api_key,
                base_url=llm_config.base_url,
                api_version=llm_config.api_version,
                token_tracker=usage,
            )
            agent.set_trace_callback(self._build_trace_bridge(stream, i18n=i18n))
            async with stream.stage("generation", source=self.name):
                answer = await agent.process(
                    user_message=context.user_message,
                    question_context=followup_question_context,
                    history_context=str(
                        context.metadata.get("conversation_context_text", "") or ""
                    ).strip(),
                    attachments=context.attachments,
                )
                if answer:
                    await stream.content(answer, source=self.name, stage="generation")
                followup_payload: dict[str, Any] = {
                    "response": answer or "",
                    "mode": "followup",
                    "question_id": followup_question_context.get("question_id", ""),
                }
                await emit_capability_result(
                    stream, followup_payload, source=self.name, usage=usage
                )
            return

        mode = str(overrides.get("mode", "custom") or "custom").strip().lower()
        topic = str(overrides.get("topic") or context.user_message or "").strip()
        num_questions = int(overrides.get("num_questions", 1) or 1)
        difficulty = str(overrides.get("difficulty", "") or "")
        raw_types = overrides.get("question_types") or []
        question_types = list(raw_types) if isinstance(raw_types, list) else []
        raw_counts = overrides.get("per_type_counts") or {}
        per_type_counts = (
            {str(k): int(v) for k, v in raw_counts.items() if isinstance(v, int) and v > 0}
            if isinstance(raw_counts, dict)
            else {}
        )
        history_context = _filter_quiz_history(
            str(context.metadata.get("conversation_context_text", "") or "").strip()
        )
        if mode != "mimic" and _is_generic_quiz_request(topic):
            contextual_topic = _recent_quiz_context(context, history_context)
            if not contextual_topic:
                await stream.error(
                    i18n.t(
                        "topic_required",
                        "Please provide a topic before generating questions.",
                    ),
                    source=self.name,
                    metadata={"code": "topic_required", "retryable": True},
                )
                return
            topic = contextual_topic
        contextual_material = ""
        contextual_headline = ""
        effective_topic = topic
        if mode != "mimic" and _is_generic_quiz_request(
            str(overrides.get("topic") or context.user_message or "").strip()
        ):
            contextual_material, contextual_headline = _recent_quiz_parts(
                context, history_context
            )
            effective_topic = (
                contextual_headline
                or "the material from our recent conversation"
            )

        from cuneifox.services.model_selection.tasks import (
            TaskKind,
            task_llm_scope,
        )

        if mode != "mimic":
            # New custom-mode pipeline: explore → plan → per-question quiz loop.
            # The pipeline owns its own stream.content / stream.result emission;
            # nothing here to render afterwards.
            from cuneifox.agents.question.history import load_session_quiz_history
            from cuneifox.agents.question.pipeline import QuestionPipeline
            from cuneifox.agents.question.request_config import (
                build_question_runtime_config,
            )
            from cuneifox.services.config import load_config_with_main

            if not topic:
                await stream.error(
                    i18n.t(
                        "topic_required",
                        "Topic is required for custom question generation.",
                    ),
                    source=self.name,
                )
                return

            if _should_use_fast_quiz(context, llm_config):
                await self._run_fast_quiz(
                    stream=stream,
                    topic=effective_topic,
                    source_notes=contextual_material,
                    num_questions=num_questions,
                    difficulty=difficulty,
                    question_types=question_types,
                    per_type_counts=per_type_counts,
                    i18n=i18n,
                )
                return

            quiz_history = await load_session_quiz_history(context.session_id or "")
            runtime_config = build_question_runtime_config(
                base_config=load_config_with_main("main.yaml"),
            )
            # The original quiz pipeline drives an exploration agent loop and
            # a planner; the 1.5B model tends to loop on the action-label
            # protocol and plan nothing. Use the pinned quiz task model while
            # keeping the user's default chat model untouched.
            with task_llm_scope(TaskKind.QUIZ_STUDIO_GENERATION):
                pipeline = QuestionPipeline(
                    language=context.language,
                    kb_name=kb_name,
                    enabled_tools=list(context.enabled_tools or []),
                    runtime_config=runtime_config,
                )
                await pipeline.run(
                    context=context,
                    user_message=topic,
                    num_questions=num_questions,
                    difficulty=difficulty,
                    question_types=question_types,
                    per_type_counts=per_type_counts,
                    conversation_context=history_context,
                    attachments=context.attachments,
                    quiz_history=quiz_history,
                    stream=stream,
                )
            return

        # Mimic mode — also runs through QuestionPipeline, but parses the
        # exam paper into templates first and passes them via
        # ``templates_override`` so explore + plan are skipped.
        with task_llm_scope(TaskKind.QUIZ_STUDIO_GENERATION):
            await self._run_mimic_mode(
                context=context,
                stream=stream,
                kb_name=kb_name,
                output_dir=output_dir,
                overrides=overrides,
                history_context=history_context,
                num_questions=num_questions,
                i18n=i18n,
            )

    async def _run_fast_quiz(
        self,
        *,
        stream: StreamBus,
        topic: str,
        source_notes: str,
        num_questions: int,
        difficulty: str,
        question_types: list[str],
        per_type_counts: dict[str, int],
        i18n: StatusI18n,
    ) -> None:
        """Generate a quiz in one structured pass instead of the heavy pipeline."""

        from cuneifox.services.quiz_studio import (
            QuizRequest,
            generate_quiz,
        )

        request = QuizRequest(
            topic=topic,
            source_notes=source_notes,
            num_questions=num_questions,
            difficulty=difficulty,
            question_types=tuple(question_types),
            per_type_counts=per_type_counts or None,
        )
        try:
            async with stream.stage("quizzing", source=self.name):
                await stream.progress(
                    i18n.t(
                        "fast_quiz_writing",
                        "Writing the quiz questions...",
                    ),
                    source=self.name,
                    stage="quizzing",
                )
                generated = await generate_quiz(request)
        except Exception as exc:
            await stream.error(
                i18n.t(
                    "fast_quiz_failed",
                    "I couldn't generate a usable quiz. Please try a more specific topic or fewer questions.",
                ),
                source=self.name,
                metadata={
                    "code": "quiz_generation_failed",
                    "retryable": True,
                    "detail": str(exc)[:500],
                },
            )
            return

        payload = _build_fast_quiz_payload(
            generated,
            requested=num_questions,
            difficulty=difficulty,
            fallback_title=topic,
        )
        await emit_capability_result(stream, payload, source=self.name)

    async def _run_mimic_mode(
        self,
        *,
        context: UnifiedContext,
        stream: StreamBus,
        kb_name: str | None,
        output_dir,
        overrides: dict[str, Any],
        history_context: str,
        num_questions: int,
        i18n: StatusI18n | None = None,
    ) -> None:
        """Resolve an exam paper → templates → ``QuestionPipeline.run`` with
        ``templates_override``. No legacy AgentCoordinator involvement.

        Three input shapes:

        * Uploaded PDF attachment      → write to tmpfile, parse with MinerU
        * Server-side parsed directory → skip parsing, just extract questions
        * ``[Attached Documents]`` in  → no paper available; fall back to
          the user_message text          custom-mode pipeline with a
                                         "mimic the attached source" hint
                                         prefixed onto the user_message
        """
        from cuneifox.agents.question.history import load_session_quiz_history
        from cuneifox.agents.question.mimic_source import (
            parse_exam_paper_to_templates,
        )
        from cuneifox.agents.question.pipeline import QuestionPipeline
        from cuneifox.agents.question.request_config import (
            build_question_runtime_config,
        )
        from cuneifox.services.config import load_config_with_main
        from cuneifox.services.parsing.engines.mineru.config import MinerUError

        if i18n is None:
            i18n = StatusI18n(self.name, context.status_language, module="question")
        paper_path = str(overrides.get("paper_path", "") or "").strip()
        max_questions = int(overrides.get("max_questions", 10) or 10)
        pdf_attachment = next(
            (
                attachment
                for attachment in context.attachments
                if attachment.filename.lower().endswith(".pdf")
                or attachment.type == "pdf"
                or attachment.mime_type == "application/pdf"
            ),
            None,
        )

        runtime_config = build_question_runtime_config(
            base_config=load_config_with_main("main.yaml"),
        )
        pipeline = QuestionPipeline(
            language=context.language,
            kb_name=kb_name,
            enabled_tools=list(context.enabled_tools or []),
            runtime_config=runtime_config,
        )
        quiz_history = await load_session_quiz_history(context.session_id or "")

        async def _emit_parse_notice(message: str) -> None:
            async with stream.stage("exploring", source=self.name):
                await stream.thinking(message, source=self.name, stage="exploring")

        paper_bytes = await _uploaded_paper_bytes(pdf_attachment, context.session_id)
        if paper_bytes is not None:
            # Bridge MinerU's progress lines (emitted from the parser worker
            # thread) back onto the event loop so the trace panel streams them
            # live — model downloads and per-page parsing would otherwise look
            # like a silent multi-minute hang.
            loop = asyncio.get_running_loop()

            def _parse_progress(line: str) -> None:
                asyncio.run_coroutine_threadsafe(
                    stream.thinking(line, source=self.name, stage="exploring"),
                    loop,
                )

            try:
                async with stream.stage("exploring", source=self.name):
                    await stream.thinking(
                        i18n.t(
                            "parsing_uploaded",
                            "Parsing uploaded exam paper and extracting templates...",
                        ),
                        source=self.name,
                        stage="exploring",
                    )
                    # The parser reopens the paper by path. Windows refuses that
                    # while a delete-on-close NamedTemporaryFile still holds it,
                    # so write the file and close it before parsing.
                    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
                        temp_pdf = Path(temp_dir) / "paper.pdf"
                        temp_pdf.write_bytes(paper_bytes)
                        templates, _ = await parse_exam_paper_to_templates(
                            temp_pdf,
                            max_questions=max_questions,
                            paper_mode="upload",
                            output_dir=output_dir,
                            progress_callback=_parse_progress,
                        )
            except MinerUError as exc:
                await stream.error(str(exc), source=self.name)
                return
            await pipeline.run(
                context=context,
                user_message=context.user_message,
                num_questions=len(templates) or num_questions,
                difficulty="",
                conversation_context=history_context,
                attachments=context.attachments,
                quiz_history=quiz_history,
                templates_override=templates,
                stream=stream,
            )
            return

        if paper_path:
            await _emit_parse_notice(
                i18n.t(
                    "parsing_directory",
                    "Loading parsed exam paper and extracting templates...",
                )
            )
            try:
                templates, _ = await parse_exam_paper_to_templates(
                    paper_path,
                    max_questions=max_questions,
                    paper_mode="parsed",
                    output_dir=output_dir,
                )
            except MinerUError as exc:
                await stream.error(str(exc), source=self.name)
                return
            await pipeline.run(
                context=context,
                user_message=context.user_message,
                num_questions=len(templates) or num_questions,
                difficulty="",
                conversation_context=history_context,
                attachments=context.attachments,
                quiz_history=quiz_history,
                templates_override=templates,
                stream=stream,
            )
            return

        if "[Attached Documents]" in context.user_message:
            # No paper available — degrade to custom-mode generation but
            # bias the pipeline toward shadowing the attached source by
            # prefixing the user message with an explicit instruction.
            mimic_hint = (
                "[Mimic the attached source document as closely as possible: "
                "style, difficulty, structure, and assessed concepts.]\n\n"
            )
            await pipeline.run(
                context=context,
                user_message=mimic_hint + context.user_message,
                num_questions=max_questions,
                difficulty="",
                conversation_context=history_context,
                attachments=context.attachments,
                quiz_history=quiz_history,
                stream=stream,
            )
            return

        await stream.error(
            i18n.t(
                "mimic_needs_paper",
                "Mimic mode requires either an uploaded PDF or a parsed exam directory.",
            ),
            source=self.name,
        )

    def _build_trace_bridge(self, stream: StreamBus, i18n: StatusI18n | None = None):
        async def _trace_bridge(update: dict[str, Any]) -> None:
            event = str(update.get("event", "") or "")
            stage = str(update.get("phase") or update.get("stage") or "generation")
            base_metadata = {
                key: value
                for key, value in update.items()
                if key
                not in {"event", "state", "response", "chunk", "result", "tool_name", "tool_args"}
            }

            if event == "llm_call":
                state = str(update.get("state", "running"))
                label = str(update.get("label", "") or "")
                if state == "running":
                    await stream.progress(
                        message=label,
                        source=self.name,
                        stage=stage,
                        metadata=merge_trace_metadata(
                            base_metadata,
                            {"trace_kind": "call_status", "call_state": "running"},
                        ),
                    )
                    return
                if state == "streaming":
                    chunk = str(update.get("chunk", "") or "")
                    if chunk:
                        await stream.thinking(
                            chunk,
                            source=self.name,
                            stage=stage,
                            metadata=merge_trace_metadata(
                                base_metadata,
                                {"trace_kind": "llm_chunk"},
                            ),
                        )
                    return
                if state == "complete":
                    was_streaming = update.get("streaming", False)
                    if not was_streaming:
                        response = str(update.get("response", "") or "")
                        if response:
                            await stream.thinking(
                                response,
                                source=self.name,
                                stage=stage,
                                metadata=merge_trace_metadata(
                                    base_metadata,
                                    {"trace_kind": "llm_output"},
                                ),
                            )
                    await stream.progress(
                        message="",
                        source=self.name,
                        stage=stage,
                        metadata=merge_trace_metadata(
                            base_metadata,
                            {"trace_kind": "call_status", "call_state": "complete"},
                        ),
                    )
                    return
                if state == "error":
                    fallback = (
                        i18n.t("llm_call_failed", "LLM call failed.")
                        if i18n is not None
                        else "LLM call failed."
                    )
                    await stream.error(
                        str(update.get("response", "") or fallback),
                        source=self.name,
                        stage=stage,
                        metadata=merge_trace_metadata(
                            base_metadata,
                            {"trace_kind": "call_status", "call_state": "error"},
                        ),
                    )
                    return

            if event == "tool_call":
                await stream.tool_call(
                    tool_name=str(update.get("tool_name", "") or "tool"),
                    args=update.get("tool_args", {}) or {},
                    source=self.name,
                    stage=stage,
                    metadata=merge_trace_metadata(
                        base_metadata,
                        {"trace_kind": "tool_call"},
                    ),
                )
                return

            if event == "tool_result":
                state = str(update.get("state", "complete"))
                result = str(update.get("result", "") or "")
                if state == "error":
                    await stream.error(
                        result,
                        source=self.name,
                        stage=stage,
                        metadata=merge_trace_metadata(
                            base_metadata,
                            {"trace_kind": "tool_result"},
                        ),
                    )
                    return
                await stream.tool_result(
                    tool_name=str(update.get("tool_name", "") or "tool"),
                    result=result,
                    source=self.name,
                    stage=stage,
                    metadata=merge_trace_metadata(
                        base_metadata,
                        {"trace_kind": "tool_result"},
                    ),
                )

        return _trace_bridge


async def _uploaded_paper_bytes(attachment: Attachment | None, session_id: str) -> bytes | None:
    """Bytes of the uploaded exam paper, or ``None`` when the turn has none.

    The turn executor keeps every upload in the attachment store and clears the
    inline ``base64`` of each document it has extracted, so a paper sent from
    the web composer arrives here as a stored attachment only.
    """
    if attachment is None:
        return None
    if attachment.base64:
        return base64.b64decode(attachment.base64)
    if not (attachment.id and session_id):
        return None
    from cuneifox.services.storage import get_attachment_store

    path = get_attachment_store().resolve_path(
        session_id=session_id, attachment_id=attachment.id, filename=attachment.filename
    )
    if path is None:
        return None
    return await asyncio.to_thread(path.read_bytes)
