"""The prospect brief the main agent returns for a deep-dive (D-041).

Contract: docs/agents/main-agent.md.

Stays inside Claude's schema subset (no min/max or length limits): limits are enforced in code.
The model never writes URLs, dates or titles: code adds them from the cited source id.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

SsiService = Literal[
    "AI services",
    "Data and analytics",
    "Cloud services",
    "Digital consulting",
    "Software development",
    "Industry 4.0",
]
Verdict = Literal["strong", "possible", "weak", "insufficient_evidence"]
SignalKind = Literal[
    "funding", "hiring", "launch", "expansion", "leadership", "partnership", "other"
]


class Fact(BaseModel):
    id: str = Field(description="F1, F2, ... for facts; G1, G2, ... for signals.")
    text: str = Field(description="One sentence, in your own words.")
    quote: str = Field(
        description="Copied character for character from the cited result's excerpt, 3 to 25 words."
    )
    source_id: str = Field(description="The result's number as given, e.g. S2.")


class Signal(Fact):
    kind: SignalKind


class Fit(BaseModel):
    explanation: str = Field(
        description="2 or 3 sentences linking specific facts or signals to SSI services."
    )
    based_on: list[str] = Field(description="The fact and signal ids the explanation uses.")
    verdict: Verdict
    ssi_services: list[SsiService] = Field(description="Only the services the explanation names.")


class ProspectBrief(BaseModel):
    company: str = Field(description="The company's name as the sources write it.")
    website: str | None = Field(
        description="The company's domain if a result shows it, e.g. acme.com; else null."
    )
    about: list[Fact] = Field(description="2 to 4 facts on what the company does.")
    signals: list[Signal] = Field(description="Up to 5 recent events; empty beats padding.")
    fit: Fit
    angle: str = Field(
        description="One or two sentences a salesperson could open with, tied to one "
        "specific signal or fact."
    )
    gaps: list[str] = Field(
        description="Up to 4 short items the salesperson would want but you couldn't find."
    )


class BriefUpdate(BaseModel):
    """What update_brief adds to the chat's saved brief; fit and angle stay as researched."""

    website: str | None = Field(
        default=None,
        description="The company's own domain, e.g. acme.com, when a result in this run is "
        "hosted on it; only if the brief has none.",
    )
    about: list[Fact] = Field(
        default=[],
        description="New facts from this run's search results only; code numbers them.",
    )
    signals: list[Signal] = Field(
        default=[],
        description="New recent events from this run's search results only; code numbers them.",
    )
    add_gaps: list[str] = Field(
        default=[], description="Short items you searched for in this run but couldn't find."
    )
    resolved_gaps: list[str] = Field(
        default=[],
        description="The brief's gaps that this update answers, copied exactly as written.",
    )


def brief_as_text(brief: dict[str, Any]) -> str:
    """A saved brief as short plain text, for the next turn's compact history. It says where the
    facts came from: without that, the model treats its own earlier brief as unsourced claims
    and disowns it (seen in M1's slice 1b review)."""
    lines = [
        f"Prospect brief: {brief.get('company', '')}",
        "(You researched this with web search earlier in this chat; code checked every fact "
        "below against its search result.)",
        f"Website: {brief.get('website') or 'not known'}",
    ]

    def sourced(item: dict[str, Any]) -> str:
        domain = (item.get("source") or {}).get("domain")
        return f"{item.get('text', '')} (source: {domain})" if domain else item.get("text", "")

    for fact in brief.get("about", []):
        lines.append(f"- {fact.get('id', '')}: {sourced(fact)}")
    for signal in brief.get("signals", []):
        kind = signal.get("kind", "other")
        lines.append(f"- {signal.get('id', '')} Signal ({kind}): {sourced(signal)}")
    fit = brief.get("fit", {})
    lines.append(f"Fit: {fit.get('verdict', '')}. {fit.get('explanation', '')}")
    if brief.get("angle"):
        lines.append(f"Opening angle: {brief['angle']}")
    if brief.get("gaps"):
        lines.append("Not found: " + "; ".join(brief["gaps"]))
    return "\n".join(lines)
