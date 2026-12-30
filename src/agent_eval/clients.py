"""Model clients behind one interface, so the agent loop never knows which it talks to.

Responses are plain dicts in the Messages API shape. That is what a recording stores, so
a replayed response and a live one reach the agent in the same form.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

import anthropic

Message = dict[str, Any]
Response = dict[str, Any]

RECORDING_SCHEMA_VERSION = 1
# room for thinking plus a short answer, and still safe without streaming
MAX_TOKENS = 16_000


class ReplayError(RuntimeError):
    """A recording is malformed or does not cover the request it was asked to answer."""


class ModelClient(Protocol):
    def create(self, *, system: str, tools: list[dict], messages: list[Message]) -> Response:
        """Return the model's next response to ``messages``."""
        ...


class AnthropicClient:
    """Calls the real API. The SDK reads the credentials from the environment."""

    def __init__(self, model: str, sdk: anthropic.Anthropic | None = None) -> None:
        self._model = model
        self._sdk = sdk or anthropic.Anthropic()

    def create(self, *, system: str, tools: list[dict], messages: list[Message]) -> Response:
        try:
            response = self._sdk.messages.create(
                model=self._model,
                max_tokens=MAX_TOKENS,
                system=system,
                tools=tools,
                messages=messages,
            )
        except TypeError as error:
            # how the SDK reports missing credentials, before sending anything
            if "authentication method" not in str(error):
                raise
            raise anthropic.AnthropicError("no API credentials; set ANTHROPIC_API_KEY") from error
        return response.to_dict(mode="json")


class ReplayClient:
    """Serves the responses of one recorded run, in order, without network access.

    It checks the question, not the whole request: a changed tool result must reach the
    scorers as a wrong answer instead of stopping the run here.
    """

    def __init__(self, question: str, responses: list[Response]) -> None:
        self._question = question
        self._responses = responses
        self._served = 0

    @classmethod
    def from_file(cls, path: Path) -> ReplayClient:
        try:
            recording = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ReplayError(f"{path} is not valid JSON: {error}") from error
        version = recording.get("schema_version") if isinstance(recording, dict) else None
        if version != RECORDING_SCHEMA_VERSION:
            raise ReplayError(
                f"{path} has schema_version {version}, expected {RECORDING_SCHEMA_VERSION}"
            )
        try:
            return cls(recording["question"], recording["responses"])
        except KeyError as error:
            raise ReplayError(f"{path} has no {error} field") from error

    @property
    def question(self) -> str:
        return self._question

    @property
    def remaining(self) -> int:
        """Responses not served yet; above zero after a run means it ended early."""
        return len(self._responses) - self._served

    def create(self, *, system: str, tools: list[dict], messages: list[Message]) -> Response:
        asked = messages[0]["content"]
        if asked != self._question:
            raise ReplayError(f"recording answers {self._question!r}, not {asked!r}")
        if not self.remaining:
            raise ReplayError(f"recording has only {len(self._responses)} responses")
        response = self._responses[self._served]
        self._served += 1
        return response


class RecordingClient:
    """Wraps another client and keeps its responses, to save them for replay."""

    def __init__(self, inner: ModelClient) -> None:
        self._inner = inner
        self._question: str | None = None
        self._responses: list[Response] = []

    def create(self, *, system: str, tools: list[dict], messages: list[Message]) -> Response:
        self._question = messages[0]["content"]
        response = self._inner.create(system=system, tools=tools, messages=messages)
        self._responses.append(response)
        return response

    def save(self, path: Path) -> None:
        recording = {
            "schema_version": RECORDING_SCHEMA_VERSION,
            "origin": "recorded",
            "question": self._question,
            "responses": self._responses,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(recording, indent=2, ensure_ascii=False) + "\n"
        path.write_bytes(text.encode("utf-8"))
