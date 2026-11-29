"""The Emailer subagent (contract: docs/agents/emailer.md; plans: M2, M5).

Writes one sales email: by default a cold email from the chat's checked brief; on the main
agent's short `instructions`, any other (a follow-up, a meeting request, a reply), with
the chat's earlier emails to the recipient as the thread (D-055). It has no tools (D-049):
code builds its input from the source-checked facts, checks each draft with the code gate
(`ModelRetry` sends a failing draft back) and sends the passing email to Sandbox mail: code
saves it as an `email` event (the outbox), and no email leaves the app (D-034).
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.output import ToolOutput
from pydantic_ai.usage import RunUsage, UsageLimits

from app.agents.handoff import Emit, HandoffResult, Handoffs, StopGuard, hand_off
from app.checks.competitors import names_firm
from app.checks.email_gate import (
    CHECKS_PASSED,
    check_draft,
    find_emails,
    text_issues,
    unbacked_numbers,
)

_HERE = Path(__file__).resolve().parent
PROMPT: Final = (_HERE / "prompts" / "emailer.md").read_text(encoding="utf-8").strip()
SSI_PROFILE: Final = (_HERE / "ssi_profile.md").read_text(encoding="utf-8").strip()

AGENT: Final = "emailer"
SENDER: Final = "A-SDR for SSI"
SIGN_OFF: Final = "Best regards,\nThe SSI team"
GATE_RETRIES: Final = 2
USAGE_LIMITS: Final = UsageLimits(request_limit=4, total_tokens_limit=60_000)
MAX_TOKENS: Final = 4_000
MAX_INSTRUCTIONS: Final = 300
THREAD_SIZE: Final = 2  # earlier emails to the same recipient the Emailer sees


class EmailJob(BaseModel):
    """What the main agent chooses; code loads everything else."""

    to_email: str | None = None  # an address the user typed (the M2 path)
    to_name: str | None = None
    lead_with: list[str] = []
    lead_id: str | None = None  # a verified lead of this chat (L1…), from the Lead Finder
    # The email's purpose and ask, for anything but a first-touch cold email (D-049, M5).
    instructions: str | None = None


class EmailDraft(BaseModel):
    subject: str = Field(description="3 to 90 characters, specific to the prospect.")
    body: str = Field(
        description="Starts with the greeting ('Hi Sam,' or 'Hi,'); 50 to 180 words (30 to 180 "
        "for a follow-up in a thread); no sign-off, links, addresses or placeholders."
    )
    uses: list[str] = Field(
        description="The fact and signal ids the email relies on, plus any win point id (W1); "
        "may be empty only for a follow-up or an email without facts."
    )


class NeedsInput(BaseModel):
    gaps: list[str] = Field(description="Short items saying what is missing to write the email.")


class EmailerContext(Protocol):
    """The run state the Emailer uses. The main agent's `MainDeps` provides it."""

    @property
    def emit(self) -> Emit: ...
    @property
    def handoffs(self) -> Handoffs: ...
    @property
    def brief(self) -> dict[str, Any] | None: ...  # the chat's latest checked brief
    @property
    def user_texts(self) -> list[str]: ...  # every user message of this chat, oldest first
    @property
    def latest_user_text(self) -> str: ...  # the message that started this run ("" if scheduled)
    @property
    def battlecard(self) -> dict[str, Any] | None: ...  # the chat's latest battlecard (M4)
    @property
    def leads(self) -> list[dict[str, Any]] | None: ...  # the chat's latest verified leads
    @property
    def emails(self) -> list[dict[str, Any]]: ...  # the chat's sent emails, oldest first (M5)


@dataclass
class GateDeps:
    facts: dict[str, str]  # id → its text and quote, for the gate's checks
    wins: dict[str, str] = field(default_factory=dict)  # chosen W id → text and profile lines
    rivals: list[str] = field(default_factory=list)  # firms the email must not name (D-049)
    thread: str = ""  # earlier emails to this recipient (M5): their numbers count as backed


def brief_facts(brief: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The brief's checked facts and signals, by id."""
    return {item["id"]: item for item in [*brief.get("about", []), *brief.get("signals", [])]}


def matching_battlecard(
    brief: dict[str, Any] | None, battlecard: dict[str, Any] | None
) -> dict[str, Any] | None:
    """The battlecard, only if it is about the brief's company (D-049)."""
    if not brief or not battlecard:
        return None
    prospect = (battlecard.get("prospect") or "").strip().lower()
    return battlecard if prospect == (brief.get("company") or "").strip().lower() else None


def chosen_wins(job: EmailJob, battlecard: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The battlecard's win points named in `lead_with`, in its order."""
    wanted = {i.strip().upper() for i in job.lead_with}
    return [w for w in (battlecard or {}).get("win_points", []) if w["id"] in wanted]


def rival_names(battlecard: dict[str, Any] | None) -> list[str]:
    """Every firm on the battlecard, and every rival the user named for it."""
    card = battlecard or {}
    return [c["name"] for c in card.get("competitors", [])] + list(card.get("named", []))


def thread_with(emails: list[dict[str, Any]], address: str) -> list[dict[str, Any]]:
    """The chat's last emails to this address (the thread a follow-up refers to)."""
    wanted = address.strip().lower()
    return [e for e in emails if (e.get("to_email") or "").lower() == wanted][-THREAD_SIZE:]


def instruction_issues(text: str, rivals: list[str]) -> list[str]:
    """`instructions` is the main agent's free text (D-049's exception): it carries no links,
    addresses, banned phrases, numbers or rival names, and is passed as the purpose only."""
    issues = text_issues(text)
    if unbacked_numbers(text, ""):
        issues.append("Leave numbers out of the instructions; the Emailer takes them from facts.")
    named = sorted({r for r in rivals if names_firm(text, r)})
    if named:
        issues.append("Don't name a competitor: remove " + ", ".join(named) + ".")
    return issues


def _job_message(
    job: EmailJob,
    name: str | None,
    brief: dict[str, Any] | None,
    latest: str,
    position: str | None = None,
    wins: list[dict[str, Any]] | None = None,
    company: str = "",
    thread: list[dict[str, Any]] | None = None,
) -> str:
    """The Emailer's input, built by code in a fixed order. `lead_with` keeps only ids the brief
    or the battlecard holds; the main agent's only free text is `instructions`, checked and
    framed as the purpose and ask (D-049); a chosen win point comes with the profile lines it
    rests on; the thread is earlier emails that passed the gate."""
    wins = wins or []
    known = brief_facts(brief) if brief else {}
    facts = [
        {
            "id": item["id"],
            "kind": item.get("kind", "fact"),
            "text": item.get("text", ""),
            "quote": item.get("quote", ""),
            "source": (item.get("source") or {}).get("domain", ""),
            **({"date": item["date"]} if item.get("date") else {}),
        }
        for item in known.values()
    ]
    job_data = {
        "recipient": {
            "name": name,
            **({"position": position} if position else {}),
            "greeting": f"Hi {name.split()[0]}," if name else "Hi,",
        },
        "company": company,
        "lead_with": [fact_id for fact_id in job.lead_with if fact_id in known]
        + [w["id"] for w in wins],
        "fit_services": ((brief or {}).get("fit") or {}).get("ssi_services", []),
        "facts_and_signals": facts,
    }
    if wins:
        job_data["win_points"] = [
            {"id": w["id"], "text": w["text"], "profile_lines": w.get("basis", [])} for w in wins
        ]
    parts = [
        f"<job>\n{json.dumps(job_data, ensure_ascii=False, indent=1)}\n</job>",
        f"<ssi_profile>\n{SSI_PROFILE}\n</ssi_profile>",
    ]
    if job.instructions:
        parts.append(f"<purpose_and_ask>\n{job.instructions}\n</purpose_and_ask>")
    if thread:
        earlier = [{"subject": e.get("subject", ""), "body": e.get("body", "")} for e in thread]
        parts.append(
            "<earlier_emails>\n"
            + json.dumps(earlier, ensure_ascii=False, indent=1)
            + "\n</earlier_emails>"
        )
    parts.append(f"<salesperson_message>\n{latest}\n</salesperson_message>")
    return "\n\n".join(parts)


def build_emailer_agent(model: Model) -> Agent[GateDeps, EmailDraft | NeedsInput]:
    agent: Agent[GateDeps, EmailDraft | NeedsInput] = Agent(
        model,
        name=AGENT,
        deps_type=GateDeps,
        output_type=[
            ToolOutput(EmailDraft, name="return_email", description="Return the email draft."),
            ToolOutput(
                NeedsInput,
                name="needs_input",
                description="Only when nothing specific can be written: say what is missing.",
            ),
        ],
        instructions=PROMPT,
        model_settings=AnthropicModelSettings(
            max_tokens=MAX_TOKENS,
            anthropic_effort="low",
            anthropic_cache_instructions=True,
            request_timeout=60.0,
        ),
        retries=GATE_RETRIES,
        capabilities=[StopGuard()],
    )

    @agent.output_validator
    def gate(ctx: RunContext[GateDeps], output: EmailDraft | NeedsInput) -> EmailDraft | NeedsInput:
        if isinstance(output, EmailDraft):
            deps = ctx.deps
            issues = check_draft(
                output.subject,
                output.body,
                output.uses,
                deps.facts,
                SSI_PROFILE,
                deps.wins,
                thread=deps.thread,
            )
            text = f"{output.subject}\n{output.body}"
            named = sorted({r for r in deps.rivals if names_firm(text, r)})
            if named:
                issues.append(
                    "Don't name a competitor in an email: remove " + ", ".join(named) + "."
                )
            if issues:
                raise ModelRetry(
                    "Fix these issues and return the email again:\n- " + "\n- ".join(issues)
                )
        return output

    return agent


class Emailer:
    """The main agent's `emailer` tool runs this through the handoff helper."""

    def __init__(self, model: Model) -> None:
        self.agent = build_emailer_agent(model)

    async def __call__(self, ctx: EmailerContext, job: EmailJob, *, call_id: str) -> HandoffResult:
        brief = ctx.brief
        latest = ctx.latest_user_text
        instructions = " ".join((job.instructions or "").split())
        missing: HandoffResult | None = None
        position: str | None = None
        lead = None
        if job.lead_id:
            wanted = job.lead_id.strip().upper()
            lead = next((item for item in ctx.leads or [] if item.get("id") == wanted), None)
        if lead is not None:
            # A verified lead: name, position and true address (masked in every response
            # unless SHOW_FULL_EMAILS) come from Hunter through code, never from the main
            # agent (D-052).
            address, name, position = lead["email"], lead["name"], lead.get("position")
        else:
            address = (job.to_email or "").strip().lower()
            name = (job.to_name or "").strip() or None
            whole_name = re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE) if name else None
            if whole_name and not any(whole_name.search(text) for text in ctx.user_texts):
                name = None  # only names the user wrote
        lead_company = str((lead or {}).get("company") or "")
        # Without a brief (a typed address, M5): the address's domain, never a made-up name.
        company = (brief or {}).get("company") or address.rpartition("@")[2]
        card = matching_battlecard(brief, ctx.battlecard)
        rivals = rival_names(card)
        bad_instructions = instruction_issues(instructions, rivals) if instructions else []
        if len(instructions) > MAX_INSTRUCTIONS:
            missing = HandoffResult(
                status="needs_input",
                summary="No email written: the instructions are too long.",
                gaps=[f"instructions of at most {MAX_INSTRUCTIONS} characters"],
            )
        elif bad_instructions:
            missing = HandoffResult(
                status="needs_input",
                summary="No email written: the instructions didn't pass the checks.",
                gaps=bad_instructions[:4],
            )
        elif job.lead_id and lead is None:
            missing = HandoffResult(
                status="needs_input",
                summary=f"No email written: {job.lead_id} isn't a verified lead of this chat.",
                gaps=["a lead id from the Lead Finder's result, or an address from the user"],
            )
        elif lead is not None and brief is None:
            missing = HandoffResult(
                status="needs_input",
                summary="No email written: this chat has no prospect brief yet.",
                gaps=["a prospect brief: research the company first"],
            )
        elif lead is not None and lead_company.casefold() != company.casefold():
            where = lead_company or "another company"
            missing = HandoffResult(
                status="needs_input",
                summary=f"No email written: {job.lead_id} works at {where}, not {company}.",
                gaps=[f"a decision-maker at {company}: call lead_finder for this brief"],
            )
        elif lead is None and address not in find_emails(ctx.user_texts):
            missing = HandoffResult(
                status="needs_input",
                summary="No email written: the address isn't one the user gave in this chat.",
                gaps=["the recipient's email address, as the user types it in the chat"],
            )
        job = job.model_copy(update={"instructions": instructions or None})
        thread = thread_with(ctx.emails, address)

        async def work(usage: RunUsage) -> HandoffResult:
            if missing is not None:
                return missing
            facts = {
                # The date is shown to the Emailer too, so its numbers count as backed.
                fact_id: f"{item.get('text', '')} {item.get('quote', '')} {item.get('date') or ''}"
                for fact_id, item in (brief_facts(brief) if brief else {}).items()
            }
            wins = chosen_wins(job, card)
            gate = GateDeps(
                facts=facts,
                wins={w["id"]: " ".join([w["text"], *w.get("basis", [])]) for w in wins},
                rivals=rivals,
                thread="\n".join(f"{e.get('subject', '')}\n{e.get('body', '')}" for e in thread),
            )
            try:
                result = await self.agent.run(
                    _job_message(job, name, brief, latest, position, wins, company, thread),
                    deps=gate,
                    usage=usage,
                    usage_limits=USAGE_LIMITS,
                )
            except UnexpectedModelBehavior:  # the gate's retries ran out
                return HandoffResult(
                    status="failed",
                    summary="Couldn't produce a clean draft that passed the checks.",
                )
            output = result.output
            if isinstance(output, NeedsInput):
                return HandoffResult(
                    status="needs_input",
                    summary="No email written: not enough to say.",
                    gaps=[gap.strip() for gap in output.gaps if gap.strip()][:4],
                )
            email = {
                "to_email": address,
                "to_name": name,
                "company": company,
                "subject": output.subject.strip(),
                "body": f"{output.body.strip()}\n\n{SIGN_OFF}",
                "from": SENDER,
                # A lead's address is masked on the way out unless SHOW_FULL_EMAILS (D-050).
                **({"from_lead": True} if lead is not None else {}),
            }
            event = await ctx.emit("email", {"email": email})
            ctx.emails.append(email)  # a second email in this run sees it as the thread
            ref = event.get("id") if isinstance(event, dict) else None
            return HandoffResult(
                status="done",
                ref=ref,
                summary=(
                    f'Checks passed ({CHECKS_PASSED}). Sent to Sandbox mail: "{email["subject"]}"'
                ),
            )

        return await hand_off(
            ctx.handoffs,
            ctx.emit,
            agent=AGENT,
            call_id=call_id,
            summary=f"Write to {name or address} at {company}",
            work=work,
        )
