"""
Message creation utilities for SLS Game Server.
"""

from uuid import uuid4
from a2a.types import Message, Role, TextPart, Part


def create_message(text: str, context_id: str | None = None) -> Message:
    """Create an A2A message with the given text.

    Args:
        text: The message text
        context_id: Optional context ID for conversation continuity

    Returns:
        A Message object
    """
    return Message(
        message_id=str(uuid4()),
        role=Role.user,
        parts=[Part(root=TextPart(text=text))],
        context_id=context_id,
    )
