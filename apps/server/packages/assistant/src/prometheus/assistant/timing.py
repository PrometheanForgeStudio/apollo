"""How long the model thought, for the chat to say."""

from time import monotonic
from typing import Any

from pydantic_ai.messages import ModelMessage, ModelResponse, ThinkingPart

from prometheus.assistant.turns import Emit


class Timed:
    """`emit`, timing each stretch of thinking and telling how long it was when it ends."""

    def __init__(self, emit: Emit) -> None:
        self.emit = emit
        self.took: dict[str, int] = {}
        """Seconds, by the thinking's text."""
        self._text = ""
        self._since = 0.0

    def __call__(self, event: str, data: Any) -> None:
        if event == "thinking":
            if not self._text:
                self._since = monotonic()
            self._text += data
        elif self._text:
            seconds = max(1, round(monotonic() - self._since))
            self.took[self._text] = seconds
            self._text = ""
            self.emit("thought", {"seconds": seconds})
        self.emit(event, data)

    def note(self, messages: list[ModelMessage]) -> None:
        """Keep the times on the replies, where the model never sees them."""
        for message in messages:
            if not isinstance(message, ModelResponse):
                continue
            thought = [p for p in message.parts if isinstance(p, ThinkingPart)]
            if any(p.content in self.took for p in thought):
                times = [self.took.get(p.content) for p in thought]
                message.metadata = (message.metadata or {}) | {"thought": times}
