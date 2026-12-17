"""Agentic chat capability."""

from __future__ import annotations

from cuneifox.agents.chat.agentic_pipeline import AgenticChatPipeline
from cuneifox.core.capability_protocol import TurnCapability
from cuneifox.core.context import UnifiedContext
from cuneifox.runtime.bootstrap.builtin_capabilities import builtin_capability_manifest
from cuneifox.runtime.stream_bus import StreamBus


class ChatCapability(TurnCapability):
    manifest = builtin_capability_manifest("chat")

    async def run(self, context: UnifiedContext, stream: StreamBus) -> None:
        from cuneifox.local.integration import try_local_answer

        if await try_local_answer(context, stream):
            return
        from cuneifox.capabilities.web_scout.capability import (
            search_ready,
            should_scout,
            should_use_clean_chat,
        )

        if should_use_clean_chat(context):
            from cuneifox.capabilities.web_scout.synthesis import run_tutor_turn

            if await run_tutor_turn(
                context,
                stream,
                use_search=should_scout(context) and search_ready(),
            ):
                return
        pipeline = AgenticChatPipeline(language=context.language)
        await pipeline.run(context, stream)
