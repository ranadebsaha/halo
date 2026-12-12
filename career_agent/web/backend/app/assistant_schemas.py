"""Task 21 assistant request contract.

The browser may send only its conversation. There is deliberately no field for
source context, profile data, or identity: the server assembles the trusted
context itself (app/services/assistant.py) and the user comes from the session
cookie. A body `user_id`, a `source_context`, or any unknown field is a 422 via
extra="forbid".
"""

from __future__ import annotations

from pydantic import Field

from .record_schemas import StrictModel
from .schemas import ChatMessage


class AssistantChatRequest(StrictModel):
    # Bounded so one client cannot fill the request: the server already trims the
    # replayed history further inside services/inference.py.
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
