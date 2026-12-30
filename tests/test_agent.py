import copy
import json
from pathlib import Path

import pytest

from agent_eval.agent import AgentError, run_agent
from agent_eval.catalog import generate_catalog, load_catalog
from agent_eval.clients import ReplayClient

REPO_ROOT = Path(__file__).resolve().parents[1]
RECORDING = REPO_ROOT / "evals" / "recordings" / "harbor-kettle-price.json"
CATALOG = generate_catalog()


class ScriptedClient:
    """Returns the given responses and keeps a copy of every request."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def create(self, **request):
        self.requests.append(copy.deepcopy(request))
        return self.responses.pop(0)


def search(query, call_id="toolu_1", **extra):
    arguments = {"query": query, **extra}
    return {"type": "tool_use", "id": call_id, "name": "search_catalog", "input": arguments}


def tool_use(*blocks):
    return {"stop_reason": "tool_use", "content": list(blocks)}


def answer(text):
    return {"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}


def test_replayed_price_question_uses_one_tool_call_and_cites_the_product():
    products = load_catalog(REPO_ROOT / "data" / "catalog.json")
    expected = next(p for p in products if p["name"] == "Harbor Kettle")
    client = ReplayClient.from_file(RECORDING)

    result = run_agent(client.question, client, products)

    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].name == "search_catalog"
    assert result.cited_ids == (expected["id"],)
    assert expected["id"] in result.retrieved_ids
    assert f"${expected['price_cents'] / 100:.2f}" in result.answer
    assert client.remaining == 0


def test_tool_result_reaches_the_model_with_history_unchanged():
    thinking = {"type": "thinking", "thinking": "", "signature": "opaque"}
    first = tool_use(thinking, search("Harbor Kettle"))
    client = ScriptedClient(first, answer("$208.99 [P0148]"))

    run_agent("Price of the Harbor Kettle?", client, CATALOG)

    question, assistant, tool_message = client.requests[1]["messages"]
    assert client.requests[0]["messages"] == [question]
    assert assistant == {"role": "assistant", "content": first["content"]}
    (block,) = tool_message["content"]
    assert (block["type"], block["tool_use_id"]) == ("tool_result", "toolu_1")
    assert json.loads(block["content"])["products"][0]["price_cents"] == 20_899


def test_parallel_calls_are_answered_in_one_message():
    client = ScriptedClient(
        tool_use(search("Harbor Kettle", "toolu_1"), search("Drift Kettle", "toolu_2")),
        answer("Harbor Kettle [P0148] is cheaper than Drift Kettle [P0106], unlike [P0148]."),
    )
    result = run_agent("Which is cheaper?", client, CATALOG)

    results = client.requests[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["toolu_1", "toolu_2"]
    assert result.cited_ids == ("P0148", "P0106")
    assert result.retrieved_ids == {"P0148", "P0178", "P0106"}


@pytest.mark.parametrize(
    ("block", "message"),
    [
        (search("kettle", filters={"category": "kitchen"}), "category must be one of"),
        (search("kettle", limit=5), "unknown arguments: limit"),
        ({**search("kettle"), "input": {}}, "query must be a string"),
        ({**search("kettle"), "name": "buy"}, "unknown tool: buy"),
    ],
)
def test_bad_call_is_reported_to_the_model_and_the_run_continues(block, message):
    client = ScriptedClient(tool_use(block), answer("Sorry."))
    result = run_agent("Any kettles?", client, CATALOG)

    (sent,) = client.requests[1]["messages"][-1]["content"]
    assert sent["is_error"] is True
    assert message in sent["content"]
    assert message in result.tool_calls[0].error
    assert result.retrieved_ids == frozenset()


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_early_stop_raises_without_running_its_calls(stop_reason):
    client = ScriptedClient({"stop_reason": stop_reason, "content": [search("kettle")]})
    with pytest.raises(AgentError, match=stop_reason):
        run_agent("Any kettles?", client, CATALOG)
    assert len(client.requests) == 1


def test_empty_answer_raises():
    with pytest.raises(AgentError, match="without an answer"):
        run_agent("Any kettles?", ScriptedClient(answer(" ")), CATALOG)


def test_gives_up_after_max_turns():
    client = ScriptedClient(*[tool_use(search("kettle"))] * 3)
    with pytest.raises(AgentError, match="no answer after 2 turns"):
        run_agent("Any kettles?", client, CATALOG, max_turns=2)
    assert len(client.requests) == 2
