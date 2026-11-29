"""The Lead Finder subagent (contract: docs/agents/lead-finder.md; plan: M3; D-050…D-052).

Finds a decision-maker at the brief's company: its `leads_lookup` tool pages through Hunter's
decision-makers (code sets the domain, paging, caps and masking) and the shared `web_search`
checks each one. Its output is only candidate ids with a quote, checked in code; names, titles
and addresses come from Hunter through code, so a web page can't inject a contact.
"""

import dataclasses
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Protocol

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.output import ToolOutput
from pydantic_ai.usage import RunUsage, UsageLimits

from app.agents.handoff import Emit, HandoffResult, Handoffs, StopGuard, hand_off
from app.checks.sources import has_words, public_source, quote_in_source
from app.tools.leads import Leads, LeadsCapReachedError, LeadsUnavailableError, clean_domain
from app.tools.web_search import (
    SearchUnavailableError,
    Source,
    WebSearch,
    offer_web_search,
    web_search,
)

_HERE = Path(__file__).resolve().parent
PROMPT: Final = (_HERE / "prompts" / "lead_finder.md").read_text(encoding="utf-8").strip()

AGENT: Final = "lead_finder"
LOOKUP_TOOL: Final = "lead_lookup"  # the public event's tool name
# The shared web_search, under another name: the gateway drops a tool named exactly
# "web_search" for Haiku (it never reaches the model; checked live 2026-11-29). Its public
# events keep the name web_search, so the daily search count still covers them.
SEARCH_TOOL: Final = "search_web"
USAGE_LIMITS: Final = UsageLimits(request_limit=8, total_tokens_limit=80_000)
MAX_TOKENS: Final = 3_000
CHECK_RETRIES: Final = 2
QUALIFIED_FITS: Final = frozenset({"strong", "possible"})  # D-051
ASK_FOR_ADDRESS: Final = "a contact's email address from the user (type it in the chat)"
_DOMAIN_IN_TEXT: Final = re.compile(r"(?<![@\w.-])((?:[a-z0-9-]+\.)+[a-z]{2,24})(?![\w-])", re.I)
# A quote saying the person has moved on doesn't confirm a current role.
_NOT_CURRENT: Final = re.compile(
    r"\b(?:former|formerly|ex|left|previously|departed|retired|until)\b", re.I
)


class Evidence(BaseModel):
    source_id: str = Field(description="The search result's id, such as S3.")
    quote: str = Field(description="Copied word for word from that result; names the person.")


class VerifiedContact(BaseModel):
    candidate_id: str = Field(description="The candidate's id from leads_lookup, such as C1.")
    evidence: Evidence


class Verified(BaseModel):
    contacts: list[VerifiedContact]


class NoneVerified(BaseModel):
    gaps: list[str] = Field(description="Short items saying why no candidate was confirmed.")


class LeadFinderContext(Protocol):
    """The run state the Lead Finder uses. The main agent's `MainDeps` provides it."""

    @property
    def emit(self) -> Emit: ...
    @property
    def handoffs(self) -> Handoffs: ...
    @property
    def brief(self) -> dict[str, Any] | None: ...
    @property
    def user_texts(self) -> list[str]: ...
    @property
    def latest_user_text(self) -> str: ...  # the message that started this run ("" if scheduled)
    @property
    def search(self) -> WebSearch | None: ...
    @property
    def sources(self) -> dict[str, Source]: ...

    leads: list[dict[str, Any]] | None  # set once this run's leads are saved


@dataclass
class FinderDeps:
    """One Lead Finder call's state. It provides `SearchDeps`, so the shared `web_search` runs
    here with its own per-call cap and the run's source registry (ids continue S7…)."""

    run_emit: Emit
    search: WebSearch | None
    sources: dict[str, Source]
    leads: Leads
    company: str
    domain: str
    candidates: dict[str, dict[str, Any]] = field(default_factory=dict)  # C1… → Hunter's data
    lookups: int = 0
    searches: int = 0
    consecutive_tool_failures: int = 0
    unavailable: str | None = None  # why lookups stopped (cap or outage), for the result

    async def emit(self, kind: str, data: dict[str, Any]) -> object:
        """The run's emit, with this agent's tool events tagged (`agent` on tool events)."""
        if kind in ("tool_started", "tool_finished"):
            data = {**data, "agent": AGENT}
        return await self.run_emit(kind, data)


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


async def leads_lookup(ctx: RunContext[FinderDeps]) -> str:
    """Get the next unchecked decision-maker(s) at the company from the contact database.

    Each candidate has an id (C1, C2...), a name, a position and a department; never an email.
    Call it first, then again only when a candidate couldn't be confirmed on the web. It has a
    small limit per job; when it says there are no more candidates, return what you verified.
    """
    deps = ctx.deps
    if deps.unavailable or deps.lookups >= deps.leads.max_lookups:
        return "No more candidates for this job. Return what you verified, or NoneVerified."
    deps.lookups += 1
    call_id = ctx.tool_call_id or f"lookup-{deps.lookups}"
    await deps.emit(
        "tool_started",
        {
            "call_id": call_id,
            "tool": LOOKUP_TOOL,
            "summary": f"Looking up decision-makers at {deps.domain}",
        },
    )
    failed = {"call_id": call_id, "status": "failed", "sources": []}
    try:
        lookup = await deps.leads.lookup(deps.domain, start=len(deps.candidates))
    except LeadsCapReachedError:
        deps.unavailable = "Today's lead lookups for this demo are used up."
        await deps.emit("tool_finished", {**failed, "summary": "Daily lookup limit reached"})
        return "No lookup was run: today's limit is reached. Return NoneVerified."
    except LeadsUnavailableError:
        deps.unavailable = "Lead search is unavailable right now."
        await deps.emit("tool_finished", {**failed, "summary": "Lead search is unavailable"})
        return "The contact database is unavailable. Return NoneVerified."

    shown = []
    for contact in lookup.contacts:
        candidate_id = f"C{len(deps.candidates) + 1}"
        deps.candidates[candidate_id] = contact
        shown.append(
            {
                "id": candidate_id,
                "name": f"{contact['first_name']} {contact['last_name']}",
                "position": contact["position"],
                "department": contact.get("department") or None,
            }
        )
    found = _count(len(shown), "contact") + " found" if shown else "No more decision-makers"
    summary = f"{found} (cached)" if lookup.cached and shown else found
    await deps.emit(
        "tool_finished", {"call_id": call_id, "status": "ok", "summary": summary, "sources": []}
    )
    if not shown:
        return "No candidate came back this time. Return what you verified, or NoneVerified."
    first = shown[0]
    example = f"{first['name']} {deps.company} {first['position']}"
    hint = (
        f'Next: check each candidate with search_web, for example "{example}", then return '
        "Verified with a quote from a result, or call leads_lookup for the next candidate."
    )
    return f"{json.dumps({'candidates': shown}, ensure_ascii=False)}\n{hint}"


def _check(deps: FinderDeps, contact: VerifiedContact) -> str | None:
    """Why code rejects this contact, or None. Names and titles are Hunter's, by id."""
    candidate = deps.candidates.get(contact.candidate_id.strip().upper())
    if candidate is None:
        return f"{contact.candidate_id} isn't a candidate leads_lookup gave you."
    source = deps.sources.get(contact.evidence.source_id.strip().strip("[]").upper())
    if source is None:
        return f"{contact.evidence.source_id} isn't a search result from this job."
    name = f"{candidate['first_name']} {candidate['last_name']}"
    if not quote_in_source(contact.evidence.quote, source):
        return f"The quote for {name} isn't word for word in {source.id}; copy it exactly."
    if not has_words(contact.evidence.quote, candidate["last_name"]):
        return f"The quote for {name} doesn't name them; quote the line that does."
    if _NOT_CURRENT.search(contact.evidence.quote):
        return f"The quote says {name} may no longer hold the role; take the next candidate."
    page = f"{source.title}\n{source.url}\n{source.text}"
    root = deps.domain.split(".")[0]
    if not (has_words(page, deps.company) or has_words(page, root) or deps.domain in page.lower()):
        return f"{source.id} doesn't mention {deps.company}; it may be someone else."
    return None


def _unique(contacts: list[VerifiedContact], limit: int) -> list[VerifiedContact]:
    """The first `limit` contacts, each candidate once."""
    seen: set[str] = set()
    kept = []
    for contact in contacts:
        key = contact.candidate_id.strip().upper()
        if key not in seen:
            seen.add(key)
            kept.append(contact)
    return kept[:limit]


def build_lead_finder_agent(model: Model) -> Agent[FinderDeps, Verified | NoneVerified]:
    agent: Agent[FinderDeps, Verified | NoneVerified] = Agent(
        model,
        name=AGENT,
        deps_type=FinderDeps,
        output_type=[
            ToolOutput(Verified, name="return_verified", description="Return the confirmed."),
            ToolOutput(
                NoneVerified,
                name="none_verified",
                description="Only when no candidate could be confirmed: say why.",
            ),
        ],
        instructions=PROMPT,
        model_settings=AnthropicModelSettings(
            max_tokens=MAX_TOKENS,
            anthropic_effort="low",
            anthropic_cache_instructions=True,
            request_timeout=60.0,
        ),
        retries=CHECK_RETRIES,
        capabilities=[StopGuard()],
    )
    agent.tool(leads_lookup)
    agent.tool(prepare=offer_web_search, name=SEARCH_TOOL)(web_search)

    @agent.output_validator
    def check(
        ctx: RunContext[FinderDeps], output: Verified | NoneVerified
    ) -> Verified | NoneVerified:
        if isinstance(output, Verified) and output.contacts:
            wanted = _unique(output.contacts, ctx.deps.leads.per_company)
            issues = [issue for c in wanted if (issue := _check(ctx.deps, c)) is not None]
            if issues:
                raise ModelRetry(
                    "Code couldn't accept this. Search again, take the next candidate, or "
                    "return NoneVerified:\n- " + "\n- ".join(issues)
                )
        return output

    return agent


def _names_company(domain: str, company: str) -> bool:
    """Whether the domain's first label goes with the company's name (formlabs.com for
    Formlabs, flyzipline.com for Zipline), so "Node.js" or another company's site never is."""
    label = domain.split(".")[0].replace("-", "")
    words = [w for w in re.findall(r"[a-z0-9]+", company.lower()) if len(w) >= 3]
    compact = "".join(re.findall(r"[a-z0-9]+", company.lower()))
    return bool(label) and (label in compact or any(word in label for word in words))


def find_domain(brief: dict[str, Any], user_texts: list[str]) -> str | None:
    """The brief's website, else a domain in the user's latest message that goes with the
    brief's company (the starter cards include one)."""
    website = clean_domain(brief.get("website") or "")
    if website:
        return website
    company = str(brief.get("company") or "")
    latest = user_texts[-1] if user_texts else ""
    for match in reversed(_DOMAIN_IN_TEXT.findall(latest)):
        if (domain := clean_domain(match)) and _names_company(domain, company):
            return domain
    return None


class LeadFinder:
    """The main agent's `lead_finder` tool runs this through the handoff helper."""

    def __init__(self, model: Model, leads: Leads) -> None:
        self.agent = build_lead_finder_agent(model)
        self.leads = leads

    def _precheck(self, ctx: LeadFinderContext) -> tuple[HandoffResult | None, str, str]:
        brief = ctx.brief
        missing: HandoffResult | None = None
        if brief is None:
            missing = HandoffResult(
                status="needs_input",
                summary="No lookup: this chat has no prospect brief yet.",
                gaps=["a prospect brief: research the company first"],
            )
            return missing, "", ""
        company = brief.get("company") or "the company"
        domain = find_domain(brief, [ctx.latest_user_text])
        verdict = (brief.get("fit") or {}).get("verdict")
        if domain is None:
            missing = HandoffResult(
                status="needs_input",
                summary=f"No lookup: {company}'s website isn't known.",
                gaps=[f"{company}'s website domain, from the user"],
            )
        elif verdict not in QUALIFIED_FITS:  # D-051: no credit spent on a weak fit
            missing = HandoffResult(
                status="needs_input",
                summary=f"No lookup: the brief rates SSI's fit with {company} as "
                f"{str(verdict).replace('_', ' ')}, so no contact was searched for.",
                gaps=[f"the user's go-ahead with {ASK_FOR_ADDRESS}, since the fit looks weak"],
            )
        return missing, company, domain or ""

    async def __call__(self, ctx: LeadFinderContext, *, call_id: str) -> HandoffResult:
        missing, company, domain = self._precheck(ctx)
        search = ctx.search
        if search is not None:  # its own per-call cap; the daily cap and its lock are shared
            per_call = self.leads.max_lookups * self.leads.per_company
            search = dataclasses.replace(search, max_per_run=per_call)

        async def work(usage: RunUsage) -> HandoffResult:
            if missing is not None:
                return missing
            ctx.leads = None  # a new search replaces the chat's earlier leads in this run
            deps = FinderDeps(
                run_emit=ctx.emit,
                search=search,
                sources=ctx.sources,
                leads=self.leads,
                company=company,
                domain=domain,
            )
            job = {"company": company, "domain": domain, "contacts_wanted": self.leads.per_company}
            not_verified = HandoffResult(
                status="needs_input",
                summary=f"Couldn't verify a decision-maker at {company} on the web.",
                gaps=[ASK_FOR_ADDRESS],
            )
            try:
                result = await self.agent.run(
                    f"<job>\n{json.dumps(job, ensure_ascii=False)}\n</job>",
                    deps=deps,
                    usage=usage,
                    usage_limits=USAGE_LIMITS,
                )
            except UnexpectedModelBehavior, UsageLimitExceeded, SearchUnavailableError:
                return not_verified  # checks failed too often, limits hit, or no web search
            output = result.output
            if isinstance(output, NoneVerified) or not output.contacts:
                if deps.unavailable:  # a verified contact is kept even if a later lookup failed
                    return HandoffResult(
                        status="needs_input",
                        summary=f"No contact found: {deps.unavailable.lower()}",
                        gaps=[ASK_FOR_ADDRESS],
                    )
                return not_verified
            return await self._save(ctx, deps, output, company, domain)

        return await hand_off(
            ctx.handoffs,
            ctx.emit,
            agent=AGENT,
            call_id=call_id,
            summary=f"Find a decision-maker at {company}",
            work=work,
        )

    async def _save(
        self,
        ctx: LeadFinderContext,
        deps: FinderDeps,
        output: Verified,
        company: str,
        domain: str,
    ) -> HandoffResult:
        contacts: list[dict[str, Any]] = []
        for item in _unique(output.contacts, self.leads.per_company):
            candidate = deps.candidates[item.candidate_id.strip().upper()]
            source = deps.sources[item.evidence.source_id.strip().strip("[]").upper()]
            contacts.append(
                {
                    "id": f"L{len(contacts) + 1}",
                    "name": f"{candidate['first_name']} {candidate['last_name']}",
                    "first_name": candidate["first_name"],
                    "company": company,  # the Emailer refuses a lead from another company
                    "position": candidate["position"],
                    "email": candidate["email"],  # true; masked on the way out (D-050)
                    "verification_status": candidate.get("verification_status") or "unknown",
                    "quote": item.evidence.quote.strip(),
                    "source": public_source(source),
                }
            )
        check = {"candidates": len(deps.candidates), "verified": len(contacts)}
        event = await ctx.emit(
            "leads", {"company": company, "domain": domain, "contacts": contacts, "check": check}
        )
        ctx.leads = contacts
        names = "; ".join(f"{c['name']}, {c['position']} ({c['id']})" for c in contacts)
        nth = f"{check['candidates']} candidate" + ("s" if check["candidates"] != 1 else "")
        return HandoffResult(
            status="done",
            ref=event.get("id") if isinstance(event, dict) else None,
            summary=f"Verified on the web: {names} (checked {nth})",
        )
