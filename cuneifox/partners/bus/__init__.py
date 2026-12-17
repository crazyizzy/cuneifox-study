"""Message bus module for decoupled channel-agent communication."""

from cuneifox.partners.bus.events import InboundMessage, OutboundMessage
from cuneifox.partners.bus.queue import MessageBus

__all__ = ["MessageBus", "InboundMessage", "OutboundMessage"]
