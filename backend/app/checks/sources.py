"""Source check (M1's check step, code only; docs/agents/main-agent.md, "Quality check").

Every fact and signal must cite a source this run's searches returned, and its quote must appear
in that source's text. Failing items are removed, never shown. URLs, titles and dates come from
the source, never from the model.
"""

import re
from typing import Any
from urllib.parse import urlsplit

from app.agents.brief import ProspectBrief
from app.agents.main_agent import Source

# Curly quotes and dashes, as straight ones.
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})  # noqa: RUF001
_SPACE = re.compile(r"\s+")


def _normalise(text: str) -> str:
    return _SPACE.sub(" ", text.translate(_QUOTES)).strip().lower()


def domain_of(url_or_domain: str) -> str:
    """`https://www.Example.com/x` and `www.example.com` both become `example.com`."""
    value = url_or_domain.strip().lower()
    host = urlsplit(value if "//" in value else f"//{value}").hostname or ""
    return host.removeprefix("www.")


def _public_source(source: Source) -> dict[str, Any]:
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
        source = sources.get(item.source_id.strip())
        if source is None:
            removed.append({"id": item.id, "reason": "cites a source this run didn't find"})
            return None
        quote = _normalise(item.quote)
        if not quote or quote not in _normalise(source.text):
            removed.append({"id": item.id, "reason": "quote not found in the source"})
            return None
        shown: dict[str, Any] = item.model_dump(exclude={"source_id"})
        shown["source"] = _public_source(source)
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
    if not fit["based_on"]:
        fit["verdict"] = "insufficient_evidence"
        fit["ssi_services"] = []

    website = None
    if brief.website:
        wanted = domain_of(brief.website)
        seen = {source.domain for source in sources.values()}
        if wanted and any(d == wanted or d.endswith(f".{wanted}") for d in seen):
            website = wanted

    shown_brief = {
        "company": brief.company,
        "website": website,
        "about": about,
        "signals": signals,
        "fit": fit,
        "angle": brief.angle,
        "gaps": brief.gaps,
    }
    check = {
        "verified": len(kept_ids),
        "total": len(brief.about) + len(brief.signals),
        "removed": removed,
    }
    return shown_brief, check
