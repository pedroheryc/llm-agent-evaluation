import json
import socket

import anthropic
import httpx2
import pytest

from agent_eval.clients import AnthropicClient, RecordingClient, ReplayClient, ReplayError
from agent_eval.search import SEARCH_CATALOG_TOOL

QUESTION = "What is the price of the Harbor Kettle?"
ASK = {
    "system": "Answer from the catalog.",
    "tools": [SEARCH_CATALOG_TOOL],
    "messages": [{"role": "user", "content": QUESTION}],
}


def response(text):
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "test-model",
        "content": [{"type": "text", "text": text}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def write_recording(path, **overrides):
    recording = {"schema_version": 1, "question": QUESTION, "responses": [response("a")]}
    path.write_text(json.dumps(recording | overrides))
    return path


def test_network_guard_is_active():
    with pytest.raises(AssertionError, match="must not use the network"):
        socket.create_connection(("example.com", 443))


def test_replay_serves_responses_in_order_then_stops():
    client = ReplayClient(QUESTION, [response("a"), response("b")])
    assert client.create(**ASK)["content"][0]["text"] == "a"
    assert client.remaining == 1
    assert client.create(**ASK)["content"][0]["text"] == "b"
    with pytest.raises(ReplayError, match="only 2 responses"):
        client.create(**ASK)


def test_replay_refuses_another_question():
    client = ReplayClient("Is the Pioneer Mouse in stock?", [response("a")])
    with pytest.raises(ReplayError, match="Pioneer Mouse"):
        client.create(**ASK)


def test_replay_rejects_unknown_schema_version(tmp_path):
    with pytest.raises(ReplayError, match="schema_version 2, expected 1"):
        ReplayClient.from_file(write_recording(tmp_path / "r.json", schema_version=2))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{", "not valid JSON"),
        ("[]", "schema_version None"),
        ('{"schema_version": 1, "question": "q"}', "no 'responses' field"),
    ],
)
def test_replay_rejects_malformed_file(tmp_path, text, message):
    path = tmp_path / "r.json"
    path.write_text(text)
    with pytest.raises(ReplayError, match=message):
        ReplayClient.from_file(path)


def test_recorded_run_can_be_replayed(tmp_path):
    path = tmp_path / "runs" / "r.json"
    recorder = RecordingClient(ReplayClient(QUESTION, [response("a"), response("é")]))
    live = [recorder.create(**ASK), recorder.create(**ASK)]
    recorder.save(path)

    replay = ReplayClient.from_file(path)
    assert replay.question == QUESTION
    assert [replay.create(**ASK), replay.create(**ASK)] == live


def test_anthropic_client_sends_the_request_through_the_real_sdk():
    # the SDK runs for real; only its HTTP transport is replaced
    sent = {}

    def handle(request):
        sent["path"] = request.url.path
        sent["body"] = json.loads(request.content)
        return httpx2.Response(200, json=response("P0148 costs $208.99"))

    sdk = anthropic.Anthropic(
        api_key="test",
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle)),
    )
    result = AnthropicClient("test-model", sdk=sdk).create(**ASK)

    assert sent["path"] == "/v1/messages"
    assert sent["body"] == {**ASK, "model": "test-model", "max_tokens": 16_000}
    assert result["stop_reason"] == "end_turn"
    assert result["content"][0]["text"] == "P0148 costs $208.99"
    json.dumps(result)  # must be storable in a recording
