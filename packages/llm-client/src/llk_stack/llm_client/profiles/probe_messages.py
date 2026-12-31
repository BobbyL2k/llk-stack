"""Permissive Messages profile for synthetic histories and untrusted probe outputs."""

from collections.abc import Sequence

from ..core import Block, BlockSet
from .messages import MessageBlocks, MessagesProfile, MessagesState


class MessagesProbeProfile(MessagesProfile):
    @property
    def block_set(self) -> BlockSet[MessageBlocks]:
        return BlockSet(super().block_set.types)

    def validate_append(
        self, state: MessagesState, blocks: Sequence[Block | MessageBlocks]
    ) -> None:
        """Observe premature or unexpected calls without binding any handlers."""
