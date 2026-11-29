"""The competitor check on every battlecard (D-053; docs/agents/competitor-analyst.md).

Code only. A fact is kept when its quote is word for word in the cited result and names the
rival (or the result is the rival's own site, a domain code derives from the name, never the
model's `website`). Win points are model-written text, so they must cite SSI profile lines and
pass the email gate's text rules. Removed items are never shown.
"""

import logging
import re
from typing import Any, Final

from app.agents.battlecard import CompetitorAnalysis, RivalFact
from app.agents.profile import PROFILE_ITEMS
from app.checks.email_gate import text_issues, unbacked_numbers
from app.checks.sources import has_words, public_source, quote_in_source
from app.tools.web_search import Source, domain_of

logger = logging.getLogger("app.checks.competitors")

MAX_RIVALS: Final = 3
MAX_FACTS: Final = 3
MAX_WIN_POINTS: Final = 3
MAX_WIN_WORDS: Final = 30
MAX_GAPS: Final = 4
# Words too common in firm names to identify one ("Systems", "Engineering"): text using only
# these doesn't name the firm (eval 15 read "data engineering teams" as naming Brightlane
# Engineering, and every email was rejected).
GENERIC: Final = frozenset(
    {
        "ai", "analytics", "and", "cloud", "co", "company", "consultants", "consulting",
        "consultancy", "corp", "corporation", "data", "development", "digital", "engineering",
        "global", "gmbh", "group", "inc", "info", "international", "it", "labs", "limited",
        "llc", "ltd", "outsourcing", "partners", "plc", "services", "software", "solutions",
        "systems", "tech", "technologies", "technology", "the",
    }
)  # fmt: skip
_TOKENS = re.compile(r"[^\W_]+")
_ID_REFS = re.compile(r"\s*[(\[][CPSW]\d+(?:\s*(?:,|;|and|&|-)\s*[CPSW]\d+)*[)\]]")
_SENTENCE_BREAK = re.compile(r"[.!?]\s+\S")


def _without_ids(text: str) -> str:
    return _ID_REFS.sub("", text).strip()


def name_words(name: str) -> list[str]:
    """The words that identify a firm: its name without generic words (all of it if nothing
    else is left)."""
    tokens = [t.lower() for t in _TOKENS.findall(name)]
    distinctive = [t for t in tokens if t not in GENERIC and len(t) >= 2]
    return distinctive or tokens


def names_firm(text: str, name: str) -> bool:
    """Whether `text` names the firm. The whole name always counts. Otherwise: all its
    identifying words in order when it has several ("Future Processing", so "in the future"
    doesn't); its one identifying word when that is the whole name ("Endava"); or, beside
    common words, that word capitalised ("Brightlane" for Brightlane Engineering, but not "keep
    in mind" for Software Mind)."""
    tokens = [t.lower() for t in _TOKENS.findall(name)]
    if not tokens:
        return False
    if has_words(text, name):
        return True
    distinctive = [t for t in tokens if t not in GENERIC and len(t) >= 2]
    if len(distinctive) >= 2:
        return has_words(text, " ".join(distinctive))
    if len(distinctive) == 1:
        word = distinctive[0]
        if len(tokens) == 1:
            return has_words(text, word)
        whole_word = rf"(?<![^\W_]){re.escape(word)}(?![^\W_])"
        return any(m.group(0)[0].isupper() for m in re.finditer(whole_word, text, re.IGNORECASE))
    return False  # only common words: the whole name, checked above


def is_ssi(name: str) -> bool:
    """Whether a rival is SSI itself: "SSI" as a word, or SSI's full name."""
    return "ssi" in {t.lower() for t in _TOKENS.findall(name)} or has_words(
        name, "Strategic Systems International"
    )


def is_own_domain(domain: str, name: str) -> bool:
    """Whether `domain` looks like the firm's own site: its root is one of the name's words or
    all of them run together ("epam.com" for EPAM, "sciencesoft.com" for ScienceSoft)."""
    host = domain_of(domain).removeprefix("www.")
    root = host.split(".")[0].replace("-", "") if "." in host else ""
    tokens = [t.lower() for t in _TOKENS.findall(name)]
    words = name_words(name)
    return bool(root) and root in {*words, "".join(tokens), "".join(words)}


def _same_firm(a: str, b: str) -> bool:
    a_words, b_words = set(name_words(a)), set(name_words(b))
    return bool(a_words) and (a_words <= b_words or b_words <= a_words)


def _fact_problem(fact: RivalFact, name: str, sources: dict[str, Source]) -> str | None:
    source = sources.get(fact.source_id.strip().strip("[]").upper())
    if source is None:
        return "cites a source this run didn't find"
    if not quote_in_source(fact.quote, source):
        logger.info("Competitor check removed %s: %r not in %s", fact.id, fact.quote, source.id)
        return "quote not found in the source"
    if not (names_firm(fact.quote, name) or is_own_domain(source.domain, name)):
        return "quote doesn't name the firm"
    return None


def _win_point_problem(text: str, basis: list[str], rivals: list[str]) -> str | None:
    if not basis:
        return "cites no SSI profile line"
    if any(names_firm(text, rival) for rival in rivals):
        return "names a competitor"
    if text_issues(text):
        return "has a link, an address or a banned phrase"
    if unbacked_numbers(text, " ".join(PROFILE_ITEMS[p] for p in basis)):
        return "has a number its profile lines don't back"
    if len(text.split()) > MAX_WIN_WORDS or _SENTENCE_BREAK.search(text):
        return "longer than one short sentence"
    return None


def check_battlecard(
    card: CompetitorAnalysis,
    sources: dict[str, Source],
    *,
    prospect: str,
    named: list[str],
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Returns the battlecard as shown, the check, and the structural issues that go back to
    the model (no rival survived, or a rival the user named is neither covered nor in gaps)."""
    removed: list[dict[str, str]] = []  # facts
    dropped: list[dict[str, str]] = []  # rivals and win points
    competitors: list[dict[str, Any]] = []
    total = 0
    seen_domains = {source.domain for source in sources.values()}
    for rival in card.competitors:
        name = rival.name.strip()
        if not name or len(competitors) >= MAX_RIVALS:
            continue
        if is_ssi(name) or _same_firm(name, prospect):
            dropped.append({"id": name, "reason": "is SSI or the prospect, not a competitor"})
            continue
        facts: list[dict[str, Any]] = []
        for fact in rival.facts[:MAX_FACTS]:
            total += 1
            problem = _fact_problem(fact, name, sources)
            if problem:
                removed.append({"id": fact.id, "reason": problem})
                continue
            source = sources[fact.source_id.strip().strip("[]").upper()]
            facts.append(
                {
                    "id": fact.id,
                    "text": _without_ids(fact.text),
                    "quote": fact.quote.strip(),
                    "source": public_source(source),
                }
            )
        if not facts:
            dropped.append({"id": name, "reason": "no fact passed the check"})
            continue
        website = None
        if rival.website:
            wanted = domain_of(rival.website).removeprefix("www.")
            if is_own_domain(wanted, name) and any(
                d == wanted or d.endswith(f".{wanted}") for d in seen_domains
            ):
                website = wanted
        origin = "named" if any(_same_firm(name, n) for n in named) else "found"
        competitors.append({"name": name, "website": website, "origin": origin, "facts": facts})

    rival_names = [r.name for r in card.competitors if r.name.strip()] + named
    win_points: list[dict[str, Any]] = []
    for point in card.win_points:
        if len(win_points) >= MAX_WIN_POINTS:
            break
        text = _without_ids(point.text)
        basis = [
            b for p in point.ssi_basis if (b := p.strip().strip("[]").upper()) in PROFILE_ITEMS
        ]
        problem = _win_point_problem(text, basis, rival_names)
        if problem:
            dropped.append({"id": point.id, "reason": problem})
            continue
        win_points.append(
            {
                "id": f"W{len(win_points) + 1}",
                "text": text,
                "basis": [PROFILE_ITEMS[p] for p in basis],
            }
        )

    gaps = [gap for gap in map(_without_ids, card.gaps) if gap][:MAX_GAPS]
    issues: list[str] = []
    if not competitors:
        issues.append(
            "No competitor had a fact that passed the check. Quote, word for word, a line from "
            "a result that names the firm, or search for the firm by name."
        )
    for name in named:
        covered = any(_same_firm(name, c["name"]) for c in competitors)
        if not covered and not any(names_firm(gap, name) for gap in gaps):
            issues.append(
                f"{name} was named by the salesperson: add a checked fact about it, or say in "
                "gaps why it couldn't be covered."
            )
    shown = {
        "prospect": prospect,
        "competitors": competitors,
        "win_points": win_points,
        "gaps": gaps,
    }
    check = {
        "verified": sum(len(c["facts"]) for c in competitors),
        "total": total,
        "removed": removed,
        "dropped": dropped,
    }
    return shown, check, issues
