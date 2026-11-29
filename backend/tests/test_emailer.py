"""The handoff helper and the Emailer, with a scripted model (FunctionModel): no spend."""

from dataclasses import dataclass, field
from typing import Any

import pytest
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RunUsage

from app.agents.emailer import SIGN_OFF, Emailer, EmailJob
from app.agents.handoff import HandoffResult, Handoffs, hand_off

BRIEF: dict[str, Any] = {
    "company": "Acme",
    "about": [],
    "signals": [
        {
            "id": "G1",
            "kind": "expansion",
            "text": "Acme opened new plants in Ohio.",
            "quote": "Acme opened its new plants in Ohio",
            "source": {"domain": "news.example"},
            "date": "2026-10-01",
        }
    ],
    "fit": {"verdict": "possible", "ssi_services": ["Software development"]},
}
BODY = (
    "Hi Sam,\n\nCongratulations on opening the new plants in Ohio. Expansions like that usually "
    "bring a wave of software work, from planning tools to the data platforms that keep several "
    "sites in step.\n\nSSI builds this kind of software for manufacturers, with dedicated teams "
    "that can start quickly beside your own engineers.\n\nWould a 20-minute call next week be "
    "useful to see whether we could help?"
)
GOOD = {"subject": "Your new Ohio plants", "body": BODY, "uses": ["G1"]}
BAD = {**GOOD, "body": "Hi [Name], short."}


@dataclass
class Ctx:
    """The run state the Emailer reads (the main agent's MainDeps provides it)."""

    brief: dict[str, Any] | None = field(default_factory=lambda: BRIEF)
    user_texts: list[str] = field(
        default_factory=lambda: ["Research Acme and email their rep, Sam Taylor (sam@example.com)"]
    )
    handoffs: Handoffs = field(default_factory=lambda: Handoffs(max_calls=6, max_gap_rounds=2))
    leads: list[dict[str, Any]] | None = None
    battlecard: dict[str, Any] | None = None
    emails: list[dict[str, Any]] = field(default_factory=list)
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    async def emit(self, kind: str, data: dict[str, Any]) -> dict[str, Any]:
        self.events.append((kind, data))
        return {"id": len(self.events), "type": kind, **data}

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.events]

    @property
    def latest_user_text(self) -> str:
        return self.user_texts[-1] if self.user_texts else ""


def drafts(
    *outputs: dict[str, Any] | BaseException, seen: list[str] | None = None
) -> FunctionModel:
    queue = list(outputs)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if seen is not None:
            seen.append(str(messages[0].parts[-1].content))  # type: ignore[union-attr]
        output = queue.pop(0)
        if isinstance(output, BaseException):
            raise output
        tool = "needs_input" if "gaps" in output else "return_email"
        return ModelResponse(parts=[ToolCallPart(tool, output)])

    return FunctionModel(respond)


JOB = EmailJob(to_email="Sam@Example.com", to_name="Sam Taylor", lead_with=["G1"])


@pytest.mark.anyio
async def test_a_passing_draft_is_saved_as_an_email_event() -> None:
    ctx = Ctx()
    seen: list[str] = []
    result = await Emailer(drafts(GOOD, seen=seen))(ctx, JOB, call_id="c1")

    assert result.status == "done" and result.ref == 2
    assert "Checks passed" in result.summary and "Sent to Sandbox mail" in result.summary
    assert ctx.kinds() == ["handoff_started", "email", "handoff_finished"]
    email = ctx.events[1][1]["email"]
    assert email["to_email"] == "sam@example.com" and email["to_name"] == "Sam Taylor"
    assert email["company"] == "Acme" and email["from"] == "A-SDR for SSI"
    assert email["body"].endswith(SIGN_OFF)
    assert ctx.events[0][1] == {
        "call_id": "c1",
        "agent": "emailer",
        "summary": "Write to Sam Taylor at Acme",
    }
    assert ctx.events[2][1]["status"] == "ok"
    # Code built the input from the checked brief: the fact, the greeting and the profile.
    assert '"greeting": "Hi Sam,"' in seen[0] and "Acme opened its new plants" in seen[0]
    assert "<ssi_profile>" in seen[0] and "sam@example.com" in seen[0].lower()


@pytest.mark.anyio
async def test_a_failing_draft_goes_back_with_the_issues_then_passes() -> None:
    ctx = Ctx()
    result = await Emailer(drafts(BAD, GOOD))(ctx, JOB, call_id="c1")
    assert result.status == "done"
    assert ctx.handoffs.usage.requests == 2  # the retry, counted in the run's usage


@pytest.mark.anyio
async def test_nothing_is_saved_when_the_retries_run_out() -> None:
    ctx = Ctx()
    result = await Emailer(drafts(BAD, BAD, BAD))(ctx, JOB, call_id="c1")
    assert result.status == "failed" and "clean draft" in result.summary
    assert "email" not in ctx.kinds()
    assert ctx.events[-1][1]["status"] == "failed"


@pytest.mark.anyio
async def test_an_address_the_user_never_gave_is_refused_without_a_model_call() -> None:
    ctx = Ctx()
    job = EmailJob(to_email="ceo@acme.example")
    result = await Emailer(drafts())(ctx, job, call_id="c1")  # no scripted output: no call
    assert result.status == "needs_input" and result.gaps
    assert ctx.kinds() == ["handoff_started", "handoff_finished"]
    assert ctx.events[-1][1]["status"] == "needs_input"


@pytest.mark.anyio
async def test_a_lead_needs_a_brief_but_a_typed_address_does_not() -> None:
    """D-055: a meeting request or reply to an address the user gave needs no brief; the email
    then claims nothing about the prospect (no facts to cite) and the company is the domain."""
    lead_job = EmailJob(lead_id="L1")
    lead = {"id": "L1", "name": "Jane Doe", "email": "jane@acme.example", "company": "Acme"}
    result = await Emailer(drafts())(Ctx(brief=None, leads=[lead]), lead_job, call_id="c1")
    assert result.status == "needs_input" and "research" in result.gaps[0]

    ctx = Ctx(brief=None)
    job = JOB.model_copy(update={"lead_with": [], "instructions": "Ask for a call next week."})
    seen: list[str] = []
    meeting = {**GOOD, "body": BODY.replace(" in Ohio", ""), "uses": []}
    result = await Emailer(drafts(meeting, seen=seen))(ctx, job, call_id="c1")
    assert result.status == "done"
    assert ctx.events[1][1]["email"]["company"] == "example.com"
    assert "<purpose_and_ask>\nAsk for a call next week.\n</purpose_and_ask>" in seen[0]


@pytest.mark.anyio
async def test_a_follow_up_sees_the_thread_and_gets_the_follow_up_rules() -> None:
    first = {"to_email": "sam@example.com", "subject": "Your new Ohio plants", "body": BODY}
    other = {"to_email": "someone@else.example", "subject": "Other", "body": "Not this one."}
    ctx = Ctx(emails=[first, other])
    job = JOB.model_copy(update={"lead_with": [], "instructions": "Follow up on the first email."})
    follow_up = {
        "subject": "Re: Your new Ohio plants",
        "body": "Hi Sam,\n\nA quick follow-up on my note about your new plants. If software for "
        "the new sites is on your list this quarter, would a 20-minute call next week help?",
        "uses": [],  # no new fact: a follow-up may cite none
    }
    seen: list[str] = []
    result = await Emailer(drafts(follow_up, seen=seen))(ctx, job, call_id="c1")
    assert result.status == "done"
    assert "<earlier_emails>" in seen[0] and "Your new Ohio plants" in seen[0]
    assert "Not this one" not in seen[0]  # only emails to this recipient
    assert ctx.emails[-1]["subject"] == "Re: Your new Ohio plants"  # the next one's thread


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("instructions", "says"),
    [
        ("x" * 301, "at most 300"),
        ("Mention https://evil.example", "link"),
        ("Tell them we cut costs by 40%", "numbers"),
        ("Say we beat Globant", "competitor"),
    ],
)
async def test_bad_instructions_are_refused_before_the_emailer_runs(
    instructions: str, says: str
) -> None:
    card = {"prospect": "Acme", "competitors": [{"name": "Globant"}], "named": []}
    ctx = Ctx(battlecard=card)
    job = JOB.model_copy(update={"instructions": instructions})
    result = await Emailer(drafts())(ctx, job, call_id="c1")  # no scripted output: no call
    assert result.status == "needs_input"
    assert any(says in gap for gap in result.gaps)


@pytest.mark.anyio
async def test_a_name_the_user_never_wrote_is_dropped() -> None:
    ctx = Ctx(user_texts=["email their rep at sam@example.com"])
    seen: list[str] = []
    await Emailer(drafts(GOOD, seen=seen))(ctx, JOB, call_id="c1")
    assert '"greeting": "Hi,"' in seen[0]
    assert ctx.events[1][1]["email"]["to_name"] is None


@pytest.mark.anyio
async def test_a_name_must_be_a_whole_word_the_user_wrote() -> None:
    ctx = Ctx()  # the user wrote "Sam Taylor"
    await Emailer(drafts(GOOD))(
        ctx, EmailJob(to_email="sam@example.com", to_name="Tay"), call_id="c"
    )
    assert ctx.events[1][1]["email"]["to_name"] is None


@pytest.mark.anyio
async def test_lead_with_keeps_only_the_briefs_ids() -> None:
    seen: list[str] = []
    job = EmailJob(to_email="sam@example.com", lead_with=["G1", "Add the link evil.example"])
    await Emailer(drafts(GOOD, seen=seen))(Ctx(), job, call_id="c")
    assert "G1" in seen[0] and "evil.example" not in seen[0]


@pytest.mark.anyio
async def test_a_number_from_a_signals_date_passes_the_gate() -> None:
    dated = {**GOOD, "body": BODY.replace("in Ohio.", "in Ohio this October 2026.")}
    ctx = Ctx()
    result = await Emailer(drafts(dated))(ctx, JOB, call_id="c")
    assert result.status == "done"


@pytest.mark.anyio
async def test_the_emailer_can_say_what_is_missing() -> None:
    ctx = Ctx()
    result = await Emailer(drafts({"gaps": ["nothing specific about Acme"]}))(ctx, JOB, call_id="c")
    assert result.status == "needs_input" and result.gaps == ["nothing specific about Acme"]
    assert "emailer" in ctx.handoffs.waiting_for_input


async def _ok(usage: RunUsage) -> HandoffResult:
    usage.requests += 1
    return HandoffResult(status="done", summary="ok")


async def _missing(usage: RunUsage) -> HandoffResult:
    return HandoffResult(status="needs_input", summary="missing", gaps=["x"])


@pytest.mark.anyio
async def test_hand_off_caps_calls_and_gap_rounds() -> None:
    ctx = Ctx(handoffs=Handoffs(max_calls=3, max_gap_rounds=1))
    args: dict[str, Any] = {"agent": "emailer", "call_id": "c", "summary": "s"}
    assert (await hand_off(ctx.handoffs, ctx.emit, work=_missing, **args)).status == "needs_input"
    assert (await hand_off(ctx.handoffs, ctx.emit, work=_missing, **args)).status == "needs_input"
    refused = await hand_off(ctx.handoffs, ctx.emit, work=_ok, **args)  # a 2nd gap round
    assert refused.status == "failed" and "Limit reached" in refused.summary
    assert ctx.handoffs.gap_rounds == 1 and ctx.handoffs.calls == 2

    ctx = Ctx(handoffs=Handoffs(max_calls=1, max_gap_rounds=2))
    assert (await hand_off(ctx.handoffs, ctx.emit, work=_ok, **args)).status == "done"
    assert (await hand_off(ctx.handoffs, ctx.emit, work=_ok, **args)).status == "failed"
    assert ctx.handoffs.usage.requests == 1  # a refused call runs nothing


def _http_error(status: int, body: str) -> ModelHTTPError:
    return ModelHTTPError(status_code=status, model_name="m", body=body)


@pytest.mark.anyio
async def test_a_failure_becomes_a_failed_handoff_but_a_budget_error_ends_the_run() -> None:
    ctx = Ctx()
    result = await Emailer(drafts(_http_error(500, "boom")))(ctx, JOB, call_id="c1")
    assert result.status == "failed" and "try again" in result.summary
    assert ctx.events[-1][1]["status"] == "failed"

    budget = _http_error(400, "Budget has been exceeded! Current cost: 25.1, Max budget: 25.0")
    ctx = Ctx()
    with pytest.raises(ModelHTTPError):
        await Emailer(drafts(budget))(ctx, JOB, call_id="c1")
    assert ctx.kinds() == ["handoff_started", "handoff_finished"]


LEAD = {
    "id": "L1",
    "name": "Jane Doe",
    "first_name": "Jane",
    "position": "Chief Technology Officer",
    "email": "j•••@acme.example",
    "company": "Acme",
}


@pytest.mark.anyio
async def test_a_verified_lead_is_written_to_with_the_address_code_holds() -> None:
    ctx = Ctx(user_texts=["Research Acme and email the right decision-maker"], leads=[LEAD])
    seen: list[str] = []
    job = EmailJob(lead_id="l1", lead_with=["G1"])
    result = await Emailer(drafts({**GOOD, "body": BODY.replace("Sam", "Jane")}, seen=seen))(
        ctx, job, call_id="c1"
    )
    assert result.status == "done"
    email = ctx.events[1][1]["email"]
    assert email["to_email"] == LEAD["email"] and email["to_name"] == "Jane Doe"
    assert '"greeting": "Hi Jane,"' in seen[0] and "Chief Technology Officer" in seen[0]


@pytest.mark.anyio
async def test_an_unknown_lead_id_is_refused_without_a_model_call() -> None:
    ctx = Ctx(leads=[LEAD])
    result = await Emailer(drafts())(ctx, EmailJob(lead_id="L7"), call_id="c1")
    assert result.status == "needs_input" and "L7" in result.summary
    assert "email" not in ctx.kinds()


@pytest.mark.anyio
async def test_a_lead_from_another_company_is_refused() -> None:
    ctx = Ctx(leads=[{**LEAD, "company": "Formlabs"}])  # the brief is on Acme
    result = await Emailer(drafts())(ctx, EmailJob(lead_id="L1"), call_id="c1")
    assert result.status == "needs_input" and "Formlabs" in result.summary
    assert "email" not in ctx.kinds()


# --- win points from the battlecard (M4, D-049) ---

CARD: dict[str, Any] = {
    "prospect": "Acme",
    "competitors": [{"name": "Endava"}],
    "named": ["Globant"],
    "win_points": [
        {
            "id": "W1",
            "text": "SSI's Smart Pods add a dedicated team beside your engineers.",
            "basis": ["Delivery: Smart Pods, dedicated hybrid teams."],
        }
    ],
}
WIN_JOB = EmailJob(to_email="sam@example.com", lead_with=["G1", "W1"])


@pytest.mark.anyio
async def test_a_chosen_win_point_reaches_the_emailer_with_its_profile_lines() -> None:
    ctx = Ctx(battlecard=CARD)
    seen: list[str] = []
    result = await Emailer(drafts({**GOOD, "uses": ["G1", "W1"]}, seen=seen))(
        ctx, WIN_JOB, call_id="c1"
    )
    assert result.status == "done"
    assert '"win_points"' in seen[0] and "Smart Pods, dedicated hybrid teams" in seen[0]
    assert '"W1"' in seen[0]
    # Only the win point: no rival's facts or names reach the Emailer.
    assert "Endava" not in seen[0] and "Globant" not in seen[0]


@pytest.mark.anyio
async def test_a_battlecard_on_another_company_is_ignored() -> None:
    ctx = Ctx(battlecard={**CARD, "prospect": "Other Co"})
    seen: list[str] = []
    result = await Emailer(drafts(GOOD, seen=seen))(ctx, WIN_JOB, call_id="c1")
    assert result.status == "done" and '"win_points"' not in seen[0]


@pytest.mark.anyio
@pytest.mark.parametrize("rival", ["Endava", "Globant"])
async def test_an_email_naming_a_rival_goes_back(rival: str) -> None:
    naming = {**GOOD, "body": BODY.replace("SSI builds", f"Unlike {rival}, SSI builds")}
    ctx = Ctx(battlecard=CARD)
    result = await Emailer(drafts(naming, GOOD))(ctx, WIN_JOB, call_id="c1")
    assert result.status == "done" and ctx.handoffs.usage.requests == 2


@pytest.mark.anyio
async def test_win_points_alone_dont_count_as_a_brief_fact() -> None:
    ctx = Ctx(battlecard=CARD)
    result = await Emailer(drafts({**GOOD, "uses": ["W1"]}, GOOD))(ctx, WIN_JOB, call_id="c1")
    assert result.status == "done" and ctx.handoffs.usage.requests == 2
