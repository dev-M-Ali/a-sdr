"""Source check (M1's check step, code only; docs/agents/main-agent.md, "Quality check").

Every fact and signal must cite a source this run's searches returned, and its quote must appear
in that source's text. Failing items are removed, never shown. URLs, titles and dates come from
the source, never from the model.
"""

import logging
import re
from typing import Any

from app.agents.brief import ProspectBrief
from app.tools.web_search import Source, domain_of

logger = logging.getLogger("app.checks.sources")

# Quotes match word for word, in order. Punctuation, quote marks, emoji and markdown are
# ignored: a model copying a LinkedIn post or a markdown page drops them, and they carry no
# claim.
_NOT_WORDS = re.compile(r"[\W_]+")
# A quote of a word or two ("the", "software") would match almost any page.
MIN_QUOTE_WORDS = 3
# Shown when none of the facts behind the fit survived: the model's own words can't stand.
UNSUPPORTED_FIT = (
    "The facts behind this assessment couldn't be checked against the search results, "
    "so A-SDR makes no fit call."
)
# Added when only some did: the reader should discount what rested on the removed ones.
PARTLY_UNSUPPORTED = "Some facts behind this assessment failed the source check and were removed."
NOTHING_FOUND_FIT = "Not enough public information was found to judge fit."
# "(G1, G2)", "(F2)", "[S5]", "(S2; S4)" or "(F1 and G3)": ids the reader never sees on the card.
_ID_REFS = re.compile(r"\s*[(\[][FGS]\d+(?:\s*(?:,|;|and|&|-)\s*[FGS]\d+)*[)\]]")
# The prompt asks for up to 4 gaps; code bounds the card in case the model writes more.
MAX_GAPS = 6


def _without_ids(text: str) -> str:
    return _ID_REFS.sub("", text).strip()


def _words(text: str) -> str:
    """Lower-case words separated by single spaces, padded so matches end on word boundaries."""
    return f" {_NOT_WORDS.sub(' ', text).strip().lower()} "


def has_words(text: str, words: str) -> bool:
    """Whether `words` appear in `text` word for word, in order, on word boundaries."""
    return _words(words) in _words(text)


def quote_in_source(quote: str, source: Source) -> bool:
    """The quote check shared by the brief and the Lead Finder. The model sees each result's
    title above its excerpt, so a quoted headline counts."""
    return len(quote.split()) >= MIN_QUOTE_WORDS and has_words(
        f"{source.title}\n{source.text}", quote
    )


def public_source(source: Source) -> dict[str, Any]:
    return {
        "id": source.id,
        "title": source.title,
        "url": source.url,
        "domain": source.domain,
        "published": source.published,
    }


def check_brief(
    brief: ProspectBrief, sources: dict[str, Source]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Returns the brief as shown (checked items only, each with its source) and the check."""
    removed: list[dict[str, str]] = []

    def verify(item: Any) -> dict[str, Any] | None:
        # The model may write "[S2]" (as the results show it) or "s2".
        source = sources.get(item.source_id.strip().strip("[]").upper())
        if source is None:
            removed.append({"id": item.id, "reason": "cites a source this run didn't find"})
            return None
        if len(item.quote.split()) < MIN_QUOTE_WORDS:
            removed.append({"id": item.id, "reason": "quote too short to check"})
            return None
        # The model sees each result's title above its excerpt, so a quoted headline counts.
        if _words(item.quote) not in _words(f"{source.title}\n{source.text}"):
            logger.info("Source check removed %s: %r not in %s", item.id, item.quote, source.id)
            removed.append({"id": item.id, "reason": "quote not found in the source"})
            return None
        shown: dict[str, Any] = item.model_dump(exclude={"source_id"})
        shown["text"] = _without_ids(item.text)
        shown["source"] = public_source(source)
        return shown

    about = [shown for fact in brief.about if (shown := verify(fact)) is not None]
    signals = []
    for signal in brief.signals:
        shown = verify(signal)
        if shown is not None:
            shown["date"] = shown["source"]["published"]
            signals.append(shown)

    kept_ids = {item["id"] for item in about + signals}
    fit = brief.fit.model_dump()
    fit["based_on"] = [i for i in brief.fit.based_on if i in kept_ids]
    fit["explanation"] = _without_ids(brief.fit.explanation)
    angle = _without_ids(brief.angle)
    if not fit["based_on"]:
        # Facts removed by the check, or none cited at all (nothing found): either way no call.
        explanation = UNSUPPORTED_FIT if brief.fit.based_on else NOTHING_FOUND_FIT
        fit.update(explanation=explanation, verdict="insufficient_evidence", ssi_services=[])
        angle = ""  # it would rest on unchecked facts, or on none
    elif len(fit["based_on"]) < len(brief.fit.based_on):
        # Part of the case rests on removed items. The angle often names one (a new CTO, a
        # funding round), so it goes; the explanation says what happened.
        fit["explanation"] = f"{fit['explanation']} {PARTLY_UNSUPPORTED}"
        angle = ""

    website = None
    if brief.website:
        wanted = domain_of(brief.website)
        seen = {source.domain for source in sources.values()}
        # "." rules out a bare suffix such as "com", which every domain ends with.
        if "." in wanted and any(d == wanted or d.endswith(f".{wanted}") for d in seen):
            website = wanted

    shown_brief = {
        "company": brief.company,
        "website": website,
        "about": about,
        "signals": signals,
        "fit": fit,
        "angle": angle,
        "gaps": [gap for gap in map(_without_ids, brief.gaps) if gap][:MAX_GAPS],
    }
    check = {
        "verified": len(about) + len(signals),
        "total": len(brief.about) + len(brief.signals),
        "removed": removed,
    }
    return shown_brief, check
