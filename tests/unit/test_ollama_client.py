import json
from dataclasses import replace

import httpx
import pytest

from aarav.brain.ollama_client import BrainError, OllamaClient
from aarav.core.config import load_settings

SETTINGS = replace(load_settings().brain, model="test:1b", think=False)
MESSAGES = [{"role": "user", "content": "hi"}]


def client_for(handler):
    return OllamaClient(SETTINGS, transport=httpx.MockTransport(handler))


def ndjson(*chunks):
    return httpx.Response(200, content="\n".join(json.dumps(c) for c in chunks).encode())


def test_reply_is_streamed_and_options_are_sent():
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return ndjson(
            {"message": {"content": "नम"}, "done": False},
            {"message": {"content": "स्ते"}, "done": False},
            {"message": {"content": ""}, "done": True, "eval_count": 2},
        )

    client = client_for(handler)
    assert "".join(client.stream_chat(MESSAGES)) == "नमस्ते"
    assert sent["model"] == "test:1b" and sent["think"] is False
    assert client.last_stats["eval_count"] == 2


def raise_error(exc_type):
    def handler(request):
        raise exc_type("boom", request=request)

    return handler


@pytest.mark.parametrize(
    ("handler", "message"),
    [
        (raise_error(httpx.ConnectError), "not running"),
        (raise_error(httpx.ReadError), "Lost the connection"),
        (raise_error(httpx.ReadTimeout), "too long"),
        (lambda r: httpx.Response(404, json={"error": "model not found"}), "model not found"),
        (lambda r: httpx.Response(500, content=b"oops"), "HTTP 500"),
        (lambda r: ndjson({"error": "out of memory"}), "out of memory"),
        (lambda r: ndjson({"message": {"content": "half"}, "done": False}), "cut off"),
        (lambda r: ndjson({"message": {"content": ""}, "done": True}), "empty"),
        (lambda r: httpx.Response(200, content=b"not json"), "unreadable"),
    ],
)
def test_failures_become_clear_errors(handler, message):
    with pytest.raises(BrainError, match=message):
        list(client_for(handler).stream_chat(MESSAGES))


def test_ready_check():
    ok = client_for(lambda r: httpx.Response(200, json={"models": [{"name": "test:1b"}]}))
    ok.check_ready()
    with pytest.raises(BrainError, match="ollama pull test:1b"):
        client_for(lambda r: httpx.Response(200, json={"models": []})).check_ready()
    with pytest.raises(BrainError, match="not running"):
        client_for(raise_error(httpx.ConnectError)).check_ready()


CRASH = "llama-server process has terminated: exit status 0xc0000409"


def test_a_model_that_crashes_while_starting_is_tried_once_more():
    answers = [
        httpx.Response(500, json={"error": CRASH}),
        ndjson({"message": {"content": "ok"}}, {"done": True}),
    ]
    client = client_for(lambda request: answers.pop(0))
    assert "".join(client.stream_chat(MESSAGES)) == "ok"


def test_repeated_crashes_give_a_clear_reason():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(500, json={"error": CRASH})

    with pytest.raises(BrainError, match="graphics card is full"):
        list(client_for(handler).stream_chat(MESSAGES))
    assert len(calls) == 2


def test_a_reply_that_has_begun_is_not_said_twice():
    calls = []

    def handler(request):
        calls.append(1)
        return ndjson({"message": {"content": "half"}}, {"error": CRASH})

    seen = []
    with pytest.raises(BrainError):
        for text in client_for(handler).stream_chat(MESSAGES):
            seen.append(text)
    assert seen == ["half"] and len(calls) == 1


def test_a_sleeping_ollama_is_started_once_and_waited_for():
    starts, calls = [], []

    def handler(request):
        calls.append(request.url.path)
        if len(calls) < 4:
            raise httpx.ConnectError("off")
        if request.url.path == "/api/version":
            return httpx.Response(200, json={})
        return ndjson({"message": {"content": "ok"}}, {"done": True})

    client = OllamaClient(
        SETTINGS, transport=httpx.MockTransport(handler), start_server=lambda: starts.append(1)
    )
    assert "".join(client.stream_chat([])) == "ok"
    assert starts == [1] and calls.count("/api/chat") == 2


def test_waiting_for_ollama_ends():
    client = OllamaClient(
        SETTINGS, transport=httpx.MockTransport(raise_error(httpx.ConnectError)), start_server=lambda: None
    )
    client.patience_s = 0
    with pytest.raises(BrainError, match="not running"):
        list(client.stream_chat([]))
    client.patience_s, client.should_stop = 60, lambda: True  # the Stop button
    with pytest.raises(BrainError, match="not running"):
        list(client.stream_chat([]))
