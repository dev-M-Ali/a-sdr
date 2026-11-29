"""Source check (M1's check step, code only; docs/agents/main-agent.md, "Quality check").

Every fact and signal must cite a source this run's searches returned, and its quote must appear
in that source's text. Failing items are removed, never shown. URLs, titles and dates come from
the source, never from the model.
"""

import logging
import re
from collections.abc import Sequence
from typing import Any

from app.agents.brief import BriefUpdate, Fact, ProspectBrief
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
# An updated brief's bounds (update_brief): the card stays a one-screen report.
MAX_ABOUT = 6
MAX_SIGNALS = 5
_ITEM_NUMBER = re.compile(r"^[FG](\d+)$")
_WEBSITE_GAP = re.compile(r"\b(website|domain)\b", re.IGNORECASE)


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


def check_items(
    items: Sequence[Fact], sources: dict[str, Source], *, signals: bool
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """The items whose quote is in the result they cite, each with its source (and a signal's
    date, from the source), and the removed ones with their reasons."""
    kept: list[dict[str, Any]] = []
    removed: list[dict[str, str]] = []
    for item in items:
        # The model may write "[S2]" (as the results show it) or "s2".
        source = sources.get(item.source_id.strip().strip("[]").upper())
        if source is None:
            removed.append({"id": item.id, "reason": "cites a source this run didn't find"})
            continue
        if len(item.quote.split()) < MIN_QUOTE_WORDS:
            removed.append({"id": item.id, "reason": "quote too short to check"})
            continue
        # The model sees each result's title above its excerpt, so a quoted headline counts.
        if _words(item.quote) not in _words(f"{source.title}\n{source.text}"):
            logger.info("Source check removed %s: %r not in %s", item.id, item.quote, source.id)
            removed.append({"id": item.id, "reason": "quote not found in the source"})
            continue
        shown: dict[str, Any] = item.model_dump(exclude={"source_id"})
        shown["text"] = _without_ids(item.text)
        shown["source"] = public_source(source)
        if signals:
            shown["date"] = shown["source"]["published"]
        kept.append(shown)
    return kept, removed


def check_website(website: str | None, sources: dict[str, Source]) -> str | None:
    """The website's domain if a result this run found is hosted on it, else None."""
    if not website:
        return None
    wanted = domain_of(website)
    seen = {source.domain for source in sources.values()}
    # "." rules out a bare suffix such as "com", which every domain ends with.
    if "." in wanted and any(d == wanted or d.endswith(f".{wanted}") for d in seen):
        return wanted
    return None


def names_company(domain: str, company: str) -> bool:
    """Whether the domain's first label goes with the company's name (formlabs.com for
    Formlabs, flyzipline.com for Zipline), so "Node.js" or another company's site never is."""
    label = domain.split(".")[0].replace("-", "")
    words = [w for w in re.findall(r"[a-z0-9]+", company.lower()) if len(w) >= 3]
    compact = "".join(re.findall(r"[a-z0-9]+", company.lower()))
    return bool(label) and (label in compact or any(word in label for word in words))


def check_brief(
    brief: ProspectBrief, sources: dict[str, Source]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Returns the brief as shown (checked items only, each with its source) and the check."""
    about, removed = check_items(brief.about, sources, signals=False)
    signals, removed_signals = check_items(brief.signals, sources, signals=True)
    removed += removed_signals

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

    shown_brief = {
        "company": brief.company,
        "website": check_website(brief.website, sources),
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


def _company_key(company: str) -> str | None:
    """The word a source about the company must contain: its name's first word ("Gymshark" for
    Gymshark Ltd, "Dick's" for Dick's Sporting Goods). None for a name too short to test."""
    words = [w for w in company.split() if w.lower() != "the"]
    return words[0] if words and len(words[0]) >= 3 else None


def _next_number(items: list[dict[str, Any]]) -> int:
    numbers = [int(m.group(1)) for item in items if (m := _ITEM_NUMBER.match(str(item["id"])))]
    return max(numbers, default=0) + 1


def merge_brief(
    brief: dict[str, Any],
    prior_check: dict[str, Any] | None,
    update: BriefUpdate,
    sources: dict[str, Source],
) -> tuple[dict[str, Any], dict[str, Any], list[str], list[str]]:
    """Adds an update's checked items and website to a saved brief (update_brief).

    Returns the merged brief, its check (the earlier counts plus this update's), the added
    items' ids and notes on what was not added. New items are numbered after the brief's own
    and marked `new`; fit and angle stay as researched. Existing items are never changed."""
    notes: list[str] = []
    company = str(brief.get("company", ""))
    key = _company_key(company)
    about = [{k: v for k, v in item.items() if k != "new"} for item in brief.get("about", [])]
    signals = [{k: v for k, v in item.items() if k != "new"} for item in brief.get("signals", [])]
    new_about, removed = check_items(update.about, sources, signals=False)
    new_signals, removed_signals = check_items(update.signals, sources, signals=True)
    removed += removed_signals

    added: list[str] = []
    for items, new_items, prefix, cap in (
        (about, new_about, "F", MAX_ABOUT),
        (signals, new_signals, "G", MAX_SIGNALS),
    ):
        number = _next_number(items)
        for item in new_items:
            source = sources[item["source"]["id"]]
            # Only this company's brief: a search on another company must not leak into it.
            if key and not has_words(f"{source.title}\n{source.text}", key):
                removed.append({"id": item["id"], "reason": f"its source doesn't name {company}"})
                continue
            if len(items) >= cap:
                removed.append({"id": item["id"], "reason": "the brief is full"})
                continue
            item.update(id=f"{prefix}{number}", new=True)
            number += 1
            items.append(item)
            added.append(item["id"])

    website = brief.get("website")
    gaps = [str(gap) for gap in brief.get("gaps", [])]
    if update.website and website:
        notes.append(f"the brief already has a website ({website}), so it was kept")
    elif update.website:
        checked = check_website(update.website, sources)
        if checked is None:
            notes.append(
                "website not added: no search result in this run is hosted on "
                f"{domain_of(update.website) or update.website}"
            )
        elif len(checked.split(".")[0]) < 3 or not names_company(checked, company):
            notes.append(f"website not added: {checked} doesn't match the company's name")
        else:
            website = checked
            gaps = [gap for gap in gaps if not _WEBSITE_GAP.search(gap)]

    resolved = {gap.strip() for gap in update.resolved_gaps}
    gaps = [gap for gap in gaps if gap.strip() not in resolved]
    for gap in map(_without_ids, update.add_gaps):
        if gap and gap not in gaps:
            gaps.append(gap)

    merged = {
        **brief,
        "website": website,
        "about": about,
        "signals": signals,
        "gaps": gaps[:MAX_GAPS],
    }
    prior = prior_check or {
        "verified": len(about) + len(signals) - len(added),
        "total": len(about) + len(signals) - len(added),
        "removed": [],
    }
    check = {
        "verified": prior["verified"] + len(added),
        "total": prior["total"] + len(update.about) + len(update.signals),
        "removed": [*prior["removed"], *removed],
    }
    notes += [f"your {item['id']} not added: {item['reason']}" for item in removed]
    return merged, check, added, notes
