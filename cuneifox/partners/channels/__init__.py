"""Chat channels module with plugin architecture."""

from cuneifox.partners.channels.base import BaseChannel
from cuneifox.partners.channels.manager import ChannelManager

__all__ = ["BaseChannel", "ChannelManager"]
