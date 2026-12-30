"""Agent loop: ask the model, run the catalog searches it requests, repeat until it answers."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from agent_eval.catalog import Product
from agent_eval.clients import Message, ModelClient
from agent_eval.search import SEARCH_CATALOG_TOOL, ToolInputError, search_catalog

MAX_TURNS = 6
SYSTEM_PROMPT = """\
You answer questions about a product catalog.

Look products up with the search_catalog tool and answer only from what it returns. \
After every product you mention, cite its id in square brackets, like [P0001]. \
price_cents is in US dollar cents: write 5099 as $50.99. \
If the search finds nothing that fits, say the catalog does not have it. \
Answer in one or two sentences."""


class AgentError(RuntimeError):
    """The run ended without an answer."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    input: dict[str, Any]
    returned_ids: tuple[str, ...]
    error: str | None = None


@dataclass(frozen=True)
class AgentResult:
    answer: str
    tool_calls: tuple[ToolCall, ...]

    @property
    def cited_ids(self) -> tuple[str, ...]:
        """Ids cited as ``[P0001]``, without repeats, in order of appearance."""
        return tuple(dict.fromkeys(re.findall(r"\[(P\d{4})\]", self.answer)))

    @property
    def retrieved_ids(self) -> frozenset[str]:
        return frozenset(id_ for call in self.tool_calls for id_ in call.returned_ids)


def run_agent(
    question: str,
    client: ModelClient,
    products: Sequence[Product],
    max_turns: int = MAX_TURNS,
) -> AgentResult:
    """Answer ``question``, asking the model at most ``max_turns`` times."""
    messages: list[Message] = [{"role": "user", "content": question}]
    calls: list[ToolCall] = []
    for _ in range(max_turns):
        response = client.create(
            system=SYSTEM_PROMPT, tools=[SEARCH_CATALOG_TOOL], messages=messages
        )
        stop_reason = response["stop_reason"]
        if stop_reason == "end_turn":
            answer = "".join(b["text"] for b in response["content"] if b["type"] == "text").strip()
            if not answer:
                raise AgentError("the model ended its turn without an answer")
            return AgentResult(answer=answer, tool_calls=tuple(calls))
        if stop_reason != "tool_use":
            # a refused or cut-off response can hold incomplete calls: run none of them
            raise AgentError(f"the model stopped early: {stop_reason}")

        results = []
        for block in response["content"]:
            if block["type"] == "tool_use":
                call, result = _run_tool(block, products)
                calls.append(call)
                results.append(result)
        # the full content goes back unchanged, thinking blocks included, and all the
        # results of one response go in one message
        messages = [
            *messages,
            {"role": "assistant", "content": response["content"]},
            {"role": "user", "content": results},
        ]
    raise AgentError(f"no answer after {max_turns} turns")


def _run_tool(block: dict[str, Any], products: Sequence[Product]) -> tuple[ToolCall, dict]:
    """Run one tool_use block; a bad call becomes an error result the model can correct."""
    name, arguments = block["name"], block["input"]
    result = {"type": "tool_result", "tool_use_id": block["id"]}
    try:
        if name != SEARCH_CATALOG_TOOL["name"]:
            raise ToolInputError(f"unknown tool: {name}")
        unknown = set(arguments) - {"query", "filters"}
        if unknown:
            raise ToolInputError(f"unknown arguments: {', '.join(sorted(unknown))}")
        found = search_catalog(products, arguments.get("query"), arguments.get("filters"))
    except ToolInputError as error:
        call = ToolCall(name, arguments, returned_ids=(), error=str(error))
        return call, {**result, "content": f"Error: {error}", "is_error": True}
    call = ToolCall(name, arguments, returned_ids=tuple(p["id"] for p in found["products"]))
    return call, {**result, "content": json.dumps(found)}
