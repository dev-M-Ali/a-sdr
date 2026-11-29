"""The battlecard the Competitor Analyst returns (D-053).

Contract: docs/agents/competitor-analyst.md.

Stays inside Claude's schema subset (no min/max or length limits): limits are enforced in code.
The model never writes URLs, dates or titles: code adds them from the cited source id.
"""

from typing import Any

from pydantic import BaseModel, Field

from app.agents.brief import Fact


class RivalFact(Fact):
    id: str = Field(description="C1, C2, ... numbered across the whole battlecard.")
    quote: str = Field(
        description="Copied word for word from the cited result, 3 to 25 words, and it names "
        "the firm."
    )


class Competitor(BaseModel):
    name: str = Field(description="The firm's usual name, as the sources write it.")
    website: str | None = Field(
        description="The firm's own domain if a result shows it, e.g. example.com; else null."
    )
    facts: list[RivalFact] = Field(description="1 to 3 neutral facts about the firm.")


class WinPoint(BaseModel):
    id: str = Field(description="W1, W2 or W3.")
    text: str = Field(
        description="One sentence, at most 30 words, a salesperson could say to the prospect; "
        "names no rival."
    )
    ssi_basis: list[str] = Field(description="The SSI profile line ids it rests on, e.g. P3.")


class CompetitorAnalysis(BaseModel):
    competitors: list[Competitor] = Field(description="Up to 3 likely competitors.")
    win_points: list[WinPoint] = Field(description="Up to 3 points on how SSI wins.")
    gaps: list[str] = Field(
        description="Up to 4 short items on the rivals or win points that you couldn't find."
    )


class NeedsInput(BaseModel):
    gaps: list[str] = Field(description="What the job lacks, in short items.")


def battlecard_as_text(card: dict[str, Any]) -> str:
    """A saved battlecard as one short line, for the next turn's compact history, so a follow-up
    ("now email them with our edge") can name a win point's id."""
    rivals = [c.get("name", "") for c in card.get("competitors", [])]
    names = ", ".join(rivals[:-1]) + (f" and {rivals[-1]}" if len(rivals) > 1 else "".join(rivals))
    points = "; ".join(f"{w['id']} {w['text']}" for w in card.get("win_points", []))
    line = f"(The Competitor Analyst compared SSI with {names} for {card.get('prospect', '')}"
    return f"{line}; win points: {points})" if points else f"{line}; no win points passed.)"
