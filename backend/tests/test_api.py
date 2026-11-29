"""Chat API and visitor limits, with an in-memory database and no real runs."""

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.agents.main_agent import build_main_agent
from app.config import Settings
from app.db import DatabaseUnavailableError
from app.limits import Limits, client_ip
from app.llm import build_client, main_agent_model
from app.main import create_app
from app.runs import RunEngine
from tests.fake_db import FakeDatabase
from tests.fakes import FAKE_BASE_URL, FAKE_KEY

VISITOR = "visitor-0001"


class FakeEngine(RunEngine):
    """Records starts instead of running the agent."""

    started: list[tuple[UUID, str]]
    calls: list[dict[str, Any]]
    fail_start = False
    delay = 0.0  # seconds a start takes, as the real one awaits the database

    async def start(
        self,
        chat_id: UUID,
        text: str,
        *,
        tz: str | None = None,
        scheduled: dict[str, Any] | None = None,
    ) -> UUID:
        await asyncio.sleep(self.delay)
        if self.fail_start:
            raise DatabaseUnavailableError("simulated")
        self.started.append((chat_id, text))
        self.calls.append({"tz": tz, "scheduled": scheduled})
        return uuid4()

    async def stream(self, chat_id: UUID, after_id: int) -> AsyncIterator[str]:
        yield f"data: after {after_id}\n\n"


class Setup:
    def __init__(
        self,
        budget: Callable[[], Awaitable[float | None]] | None = None,
        **overrides: Any,
    ) -> None:
        values: dict[str, Any] = {
            "litellm_api_key": FAKE_KEY,
            "litellm_base_url": FAKE_BASE_URL,
            "budget_floor_usd": 0,
            **overrides,
        }
        settings = Settings(_env_file=None, **values)
        self.db = FakeDatabase()
        self.engine = FakeEngine(
            db=self.db.as_db(),
            settings=settings,
            # As in the app: building the model fails when the gateway isn't configured.
            agent_factory=lambda: build_main_agent(
                main_agent_model(settings, client=build_client(settings))
            ),
        )
        self.engine.started = []
        self.engine.calls = []

        async def no_budget_info() -> float | None:
            return None

        self.limits = Limits(
            settings,
            self.db.as_db(),
            runs_here=lambda: self.engine.runs_here,
            budget_left=budget or no_budget_info,
        )
        self.app = create_app(settings)
        self.app.state.db, self.app.state.engine = self.db, self.engine
        self.app.state.limits = self.limits
        self.client = TestClient(self.app)

    def send(
        self, text: str = "Research Example Co", visitor: str = VISITOR, **headers: str
    ) -> Any:
        return self.client.post(
            "/api/chats", json={"text": text, "visitor_id": visitor}, headers=headers
        )


def test_new_chat_starts_a_run() -> None:
    s = Setup()
    text = "Research Example Co, a company with a very long name for the title"
    response = s.send(f"  {text}  ")
    assert response.status_code == 202
    chat_id = UUID(response.json()["chat_id"])
    assert s.db.sessions[chat_id] == text[:60]  # the title
    assert s.engine.started == [(chat_id, text)]
    listed = s.client.get("/api/chats").json()
    assert [c["id"] for c in listed] == [str(chat_id)]


@pytest.mark.anyio
async def test_outbox_lists_every_chats_emails_newest_first() -> None:
    s = Setup()
    chat = await s.db.create_session("t")
    for subject in ("First", "Second"):
        email = {"to_email": "sam@example.com", "subject": subject, "body": "Hi", "from": "x"}
        await s.db.append_event(chat, agent="main", kind="email", data={"email": email})
    await s.db.append_event(chat, agent="main", kind="message", data={"text": "not an email"})
    listed = s.client.get("/api/outbox").json()
    assert [e["subject"] for e in listed] == ["Second", "First"]
    assert listed[0]["chat_id"] == str(chat) and listed[0]["to_email"] == "sam@example.com"
    assert isinstance(listed[0]["id"], int)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("show_full", "shown"), [(False, "j•••@acme.example"), (True, "jane@acme.example")]
)
async def test_outbox_masks_a_leads_address_unless_the_toggle_is_on(
    show_full: bool, shown: str
) -> None:
    s = Setup(show_full_emails=show_full)
    chat = await s.db.create_session("t")
    email = {"to_email": "jane@acme.example", "subject": "Hi", "body": "Hi", "from_lead": True}
    await s.db.append_event(chat, agent="main", kind="email", data={"email": email})
    assert s.client.get("/api/outbox").json()[0]["to_email"] == shown
    assert s.db.events[-1]["data"]["email"]["to_email"] == "jane@acme.example"  # stored true


@pytest.mark.parametrize(
    ("text", "status", "kind"), [("x" * 1001, 413, "input_too_long"), ("   ", 422, "other")]
)
def test_bad_input_is_refused_before_any_write(text: str, status: int, kind: str) -> None:
    s = Setup()
    response = s.send(text)
    assert response.status_code == status
    assert response.json()["error_kind"] == kind
    assert s.db.sessions == {} and s.engine.started == []


def test_visitor_id_is_required() -> None:
    s = Setup()
    assert s.send(visitor="bad id!").status_code == 422


def test_not_configured_gateway_is_refused_without_writes() -> None:
    s = Setup(litellm_api_key=None, litellm_base_url=None)
    response = s.send()
    assert response.status_code == 503 and response.json()["error_kind"] == "not_configured"
    assert s.db.sessions == {}


@pytest.mark.anyio
async def test_the_recorded_run_lists_first_and_refuses_messages_before_limits() -> None:
    """D-057: read-only, so no visitor can change the demo, and a refusal costs no run."""
    s = Setup(runs_per_visitor_per_day=1, runs_per_ip_per_day=0)
    recording = await s.db.create_session("Research Gymshark")
    s.db.recorded[recording] = "Gymshark: research to follow-up"
    other = await s.db.create_session("Research Example Co")

    listed = s.client.get("/api/chats").json()
    assert [(c["id"], c["recorded"]) for c in listed] == [
        (str(recording), "Gymshark: research to follow-up"),
        (str(other), None),
    ]
    body = {"text": "Shorter please", "visitor_id": VISITOR}
    for _ in range(2):  # refused before the limit counts, so the second is refused the same way
        response = s.client.post(f"/api/chats/{recording}/messages", json=body)
        assert response.status_code == 409
        assert response.json()["error_kind"] == "recorded_chat"
    assert s.engine.started == []
    assert s.client.post(f"/api/chats/{other}/messages", json=body).status_code == 202


def test_visitor_limit_counts_per_browser() -> None:
    s = Setup(runs_per_visitor_per_day=1, runs_per_ip_per_day=0)
    assert s.send().status_code == 202
    refused = s.send()
    assert refused.status_code == 429
    assert refused.json() == {
        "error_kind": "visitor_limit",
        "message": "You've used your 1 live runs for today. Please try again tomorrow.",
    }
    assert s.send(visitor="visitor-0002").status_code == 202  # another browser
    assert len(s.db.sessions) == 2  # the refused request wrote nothing


def test_ip_ceiling_counts_across_browsers() -> None:
    s = Setup(runs_per_visitor_per_day=0, runs_per_ip_per_day=1)
    assert s.send(visitor="visitor-0001").status_code == 202
    assert s.send(visitor="visitor-0002").json()["error_kind"] == "ip_limit"


def test_limits_switched_off_with_zero() -> None:
    s = Setup(runs_per_visitor_per_day=0, runs_per_ip_per_day=0, runs_per_day=0)
    assert all(s.send().status_code == 202 for _ in range(4))


@pytest.mark.anyio
async def test_parallel_requests_cannot_overrun_a_limit() -> None:
    s = Setup(runs_per_visitor_per_day=2, runs_per_ip_per_day=0)
    s.engine.delay = 0.05
    body = {"text": "Research Example Co", "visitor_id": VISITOR}
    transport = httpx2.ASGITransport(app=s.app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        responses = await asyncio.gather(*(client.post("/api/chats", json=body) for _ in range(6)))
    assert sorted(r.status_code for r in responses) == [202, 202, 429, 429, 429, 429]
    assert len(s.engine.started) == 2 and len(s.db.sessions) == 2


@pytest.mark.anyio
async def test_daily_limit_and_busy() -> None:
    s = Setup(runs_per_day=1)
    chat = await s.db.create_session("old")
    await s.db.create_run(chat, timeout_s=60)
    assert s.send().json()["error_kind"] == "daily_limit"

    busy = Setup(max_concurrent_runs=0)
    response = busy.send()
    assert response.status_code == 503 and response.json()["error_kind"] == "busy"


def test_budget_floor_is_cached_and_fails_open() -> None:
    calls: list[int] = []

    async def low() -> float | None:
        calls.append(1)
        return 0.5

    s = Setup(budget=low, budget_floor_usd=1.0)
    assert s.send().json()["error_kind"] == "budget_floor"
    assert s.send().json()["error_kind"] == "budget_floor"
    assert len(calls) == 1  # cached for 5 minutes

    async def unknown() -> float | None:
        return None

    assert Setup(budget=unknown, budget_floor_usd=1.0).send().status_code == 202


@pytest.mark.anyio
async def test_follow_up_message() -> None:
    s = Setup()
    chat = UUID(s.send().json()["chat_id"])
    url = f"/api/chats/{chat}/messages"
    body = {"text": "And their hiring?", "visitor_id": VISITOR}
    assert s.client.post(url, json=body).status_code == 202

    await s.db.create_run(chat, timeout_s=60)  # a run in progress (another server)
    busy = s.client.post(url, json=body)
    assert busy.status_code == 409 and busy.json()["error_kind"] == "chat_busy"

    missing = s.client.post(f"/api/chats/{uuid4()}/messages", json=body)
    assert missing.status_code == 404 and missing.json()["error_kind"] == "not_found"


def test_events_route() -> None:
    s = Setup()
    chat = UUID(s.send().json()["chat_id"])
    response = s.client.get(f"/api/chats/{chat}/events?after=7")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.text == "data: after 7\n\n"
    assert s.client.get(f"/api/chats/{uuid4()}/events").status_code == 404


def _request(headers: dict[str, str]) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw, "client": ("10.0.0.9", 1234)})


def test_client_ip_prefers_proxy_set_headers() -> None:
    both = {"CF-Connecting-IP": "1.1.1.1", "X-Forwarded-For": "6.6.6.6, 10.0.0.1"}
    assert client_ip(_request(both)) == ("1.1.1.1", "cf-connecting-ip")
    assert client_ip(_request({"True-Client-IP": "2.2.2.2"})) == ("2.2.2.2", "true-client-ip")
    # The leftmost entry is whatever the client sent; the proxy appends the rightmost one.
    forwarded = {"X-Forwarded-For": "6.6.6.6, 3.3.3.3"}
    assert client_ip(_request(forwarded)) == ("3.3.3.3", "x-forwarded-for (rightmost)")
    assert client_ip(_request({})) == ("10.0.0.9", "peer")


# --- timers (M5, D-054) ---


async def _timer(
    s: Setup, due: timedelta, *, new_chat: bool = False, label: str = "Follow-up"
) -> Any:
    chat = await s.db.create_session("Formlabs")
    timer_id = await s.db.create_timer(
        chat,
        run_id=None,
        label=label,
        prompt="Send L1 a follow-up email",
        due_at=datetime.now(UTC) + due,
        new_chat=new_chat,
    )
    return chat, timer_id


def _run(s: Setup, timer_id: Any, visitor: str = VISITOR) -> Any:
    return s.client.post(
        f"/api/timers/{timer_id}/run", json={"visitor_id": visitor, "tz": "Asia/Karachi"}
    )


@pytest.mark.anyio
async def test_timers_are_listed_due_first_for_everyone() -> None:
    s = Setup()
    await _timer(s, timedelta(days=1), label="later")
    await _timer(s, -timedelta(minutes=5), label="due")
    await _timer(s, -timedelta(hours=30), label="expired")
    listed = s.client.get("/api/timers").json()
    assert [t["label"] for t in listed] == ["due", "later"]
    assert listed[0]["chat_title"] == "Formlabs" and listed[0]["status"] == "pending"
    assert listed[0]["due_at"].endswith("+00:00")


@pytest.mark.anyio
async def test_running_a_timer_continues_its_chat_as_a_scheduled_message() -> None:
    s = Setup()
    chat, timer_id = await _timer(s, timedelta(days=2))  # "Run now": not due yet
    response = _run(s, timer_id)
    assert response.status_code == 202
    assert response.json()["chat_id"] == str(chat)
    assert s.engine.started == [(chat, "Send L1 a follow-up email")]
    call = s.engine.calls[0]
    assert call["tz"] == "Asia/Karachi" and call["scheduled"]["timer_id"] == str(timer_id)
    # Once the run has started, the claim stays: a run that fails later is never retried.
    assert s.db.timers[timer_id]["status"] == "ran"
    # The first click wins; a second gets "already ran" with the chat to open.
    again = _run(s, timer_id)
    assert again.status_code == 409
    assert again.json()["error_kind"] == "timer_ran" and again.json()["chat_id"] == str(chat)
    assert len(s.engine.started) == 1


@pytest.mark.anyio
async def test_two_clicks_at_once_run_a_timer_once() -> None:
    # One server's admission lock serialises these; the cross-server race is the concurrent
    # claim_timer calls in test_db.py.
    s = Setup()
    s.engine.delay = 0.05
    chat, timer_id = await _timer(s, -timedelta(minutes=1))
    body = {"visitor_id": VISITOR, "tz": "UTC"}
    transport = httpx2.ASGITransport(app=s.app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        url = f"/api/timers/{timer_id}/run"
        responses = await asyncio.gather(*(client.post(url, json=body) for _ in range(4)))
    assert sorted(r.status_code for r in responses) == [202, 409, 409, 409]
    assert {r.json()["error_kind"] for r in responses if r.status_code == 409} == {"timer_ran"}
    assert s.engine.started == [(chat, "Send L1 a follow-up email")]


@pytest.mark.anyio
async def test_a_new_chat_timer_runs_in_a_new_chat_named_by_its_label() -> None:
    s = Setup()
    chat, timer_id = await _timer(s, -timedelta(minutes=1), new_chat=True, label="Re-check")
    s.db.runs[uuid4()] = {  # the source chat is busy; a new-chat timer doesn't care
        "session_id": chat,
        "status": "running",
        "usage": {},
        "created": time.time(),
        "deadline": time.time() + 100,
    }
    response = _run(s, timer_id)
    assert response.status_code == 202
    new_chat = UUID(response.json()["chat_id"])
    assert new_chat != chat and s.db.sessions[new_chat] == "Re-check"


@pytest.mark.anyio
async def test_timer_refusals_leave_it_pending() -> None:
    s = Setup(runs_per_visitor_per_day=1)
    chat, timer_id = await _timer(s, -timedelta(minutes=1))
    assert _run(s, uuid4()).json()["error_kind"] == "timer_not_found"
    _, expired = await _timer(s, -timedelta(hours=25))
    assert _run(s, expired).status_code == 404
    # A busy chat.
    run_id = uuid4()
    s.db.runs[run_id] = {
        "session_id": chat,
        "status": "running",
        "usage": {},
        "created": time.time(),
        "deadline": time.time() + 100,
    }
    assert _run(s, timer_id).json()["error_kind"] == "chat_busy"
    s.db.runs[run_id]["status"] = "done"
    # The clicking visitor's own limit.
    assert s.send(visitor="visitor-0002").status_code == 202
    assert _run(s, timer_id, visitor="visitor-0002").json()["error_kind"] == "visitor_limit"
    assert s.db.timers[timer_id]["status"] == "pending"
    # A run that fails to start releases the claim.
    s.engine.fail_start = True
    assert _run(s, timer_id).status_code == 503
    assert s.db.timers[timer_id]["status"] == "pending"
    s.engine.fail_start = False
    assert _run(s, timer_id).status_code == 202


@pytest.mark.anyio
async def test_the_bell_masks_addresses_in_timer_prompts() -> None:
    s = Setup()
    chat = await s.db.create_session("t")
    await s.db.create_timer(
        chat,
        run_id=None,
        label="Follow-up",
        prompt="Email dana.cole@example.com again",
        due_at=datetime.now(UTC) + timedelta(hours=1),
        new_chat=False,
    )
    assert s.client.get("/api/timers").json()[0]["prompt"] == "Email d•••@example.com again"


def test_a_message_carries_the_browsers_time_zone() -> None:
    s = Setup()
    response = s.client.post(
        "/api/chats",
        json={"text": "Research Example Co", "visitor_id": VISITOR, "tz": "Asia/Karachi"},
    )
    assert response.status_code == 202
    assert s.engine.calls == [{"tz": "Asia/Karachi", "scheduled": None}]
