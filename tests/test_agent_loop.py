import json
from types import SimpleNamespace

import httpx
import pytest
from openai import RateLimitError
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine

import app.agent.loop as loop


def tool_call(call_id, name, arguments):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))


def reply(content=None, tool_calls=None):
    """Build an object shaped like the model's response."""
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    message.model_dump = lambda exclude_none=True: {
        "role": "assistant",
        "content": content,
        "tool_calls": [
            {"id": c.id, "type": "function",
             "function": {"name": c.function.name, "arguments": c.function.arguments}}
            for c in (tool_calls or [])
        ],
    }
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeClient:
    """Plays back a list of prepared responses and records what the agent sent."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.sent = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.sent.append([dict(m) for m in kwargs["messages"]])
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def use_client(monkeypatch, responses):
    client = FakeClient(responses)
    monkeypatch.setattr(loop, "get_client", lambda: client)
    return client


def test_answers_directly_when_no_tool_is_needed(monkeypatch, db):
    use_client(monkeypatch, [reply(content="You're welcome!")])
    result = loop.run_agent("thanks", db)
    assert result["answer"] == "You're welcome!"
    assert result["tool_calls"] == []


def test_runs_a_tool_then_answers(monkeypatch, db):
    client = use_client(monkeypatch, [
        reply(tool_calls=[tool_call("c1", "get_upcoming_deadlines", {})]),
        reply(content="Nothing is open right now."),
    ])
    result = loop.run_agent("what closes soon?", db)

    assert result["answer"] == "Nothing is open right now."
    assert [t["tool"] for t in result["tool_calls"]] == ["get_upcoming_deadlines"]
    # The second request must include the tool's result, tied to the right call id
    tool_messages = [m for m in client.sent[1] if m.get("role") == "tool"]
    assert tool_messages and tool_messages[0]["tool_call_id"] == "c1"
    assert "open_now_soonest_first" in tool_messages[0]["content"]


def test_history_is_sent_after_the_system_prompt(monkeypatch, db):
    client = use_client(monkeypatch, [reply(content="ok")])
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    loop.run_agent("next question", db, history)
    roles = [m["role"] for m in client.sent[0]]
    assert roles == ["system", "user", "assistant", "user"]


def test_system_prompt_contains_todays_date(monkeypatch):
    from app.clock import today_sa
    assert today_sa().isoformat() in loop.build_system_prompt()


def test_gives_up_after_too_many_steps(monkeypatch, db):
    endless = [reply(tool_calls=[tool_call(f"c{i}", "list_bursaries", {})]) for i in range(10)]
    use_client(monkeypatch, endless)
    result = loop.run_agent("loop forever", db, max_steps=3)
    assert result["error"] == "too_many_steps"
    assert len(result["tool_calls"]) == 3


def test_broken_tool_arguments_do_not_crash_the_agent(monkeypatch, db):
    bad_call = SimpleNamespace(id="c1", function=SimpleNamespace(name="find_matches", arguments="{not json"))
    use_client(monkeypatch, [reply(tool_calls=[bad_call]), reply(content="Sorry, I need more details.")])
    result = loop.run_agent("what can I apply for?", db)
    assert result["answer"] == "Sorry, I need more details."


def test_rate_limit_from_the_provider_gives_a_friendly_message(monkeypatch, db):
    response = httpx.Response(429, request=httpx.Request("POST", "https://example.com"))
    error = RateLimitError("slow down", response=response, body=None)
    use_client(monkeypatch, [error])
    result = loop.run_agent("hello", db)
    assert result["error"] == "rate_limit"
    assert "too many requests" in result["answer"]
