"""Source check (M1's code check step)."""

from typing import Any

import pytest

from app.agents.brief import ProspectBrief
from app.checks.sources import (
    MAX_GAPS,
    NOTHING_FOUND_FIT,
    PARTLY_UNSUPPORTED,
    UNSUPPORTED_FIT,
    check_brief,
)
from app.tools.web_search import Source

SOURCES = {
    "S1": Source(
        id="S1",
        title="About Example Co",
        url="https://www.example.com/about",
        domain="example.com",
        published=None,
        text="Example Co   helps 4,000 retailers  manage “smart” stock — across Europe.",
    ),
    "S2": Source(
        id="S2",
        title="Example Co raises funding",
        url="https://news.example.org/x",
        domain="news.example.org",
        published="2026-10-01",
        text="Example Co raised a Series B to hire 50 engineers.",
    ),
}


def brief(**overrides: Any) -> ProspectBrief:
    data: dict[str, Any] = {
        "company": "Example Co",
        "website": "https://www.Example.com/",
        "about": [
            {
                "id": "F1",
                "text": "It serves retailers.",
                "quote": 'helps 4,000 retailers manage "smart" stock - across Europe',
                "source_id": "S1",
            },
            {"id": "F2", "text": "Made up.", "quote": "serves 9 million users", "source_id": "S1"},
            {"id": "F3", "text": "Unknown source.", "quote": "anything", "source_id": "S9"},
        ],
        "signals": [
            {
                "id": "G1",
                "kind": "funding",
                "text": "Raised a Series B.",
                "quote": "raised a Series B to hire 50 engineers",
                "source_id": " S2 ",
            }
        ],
        "fit": {
            "explanation": "Hiring engineers.",
            "based_on": ["F1", "G1", "F2"],
            "verdict": "strong",
            "ssi_services": ["Software development"],
        },
        "angle": "Ask about the 50 engineers.",
        "gaps": [],
    }
    data.update(overrides)
    return ProspectBrief.model_validate(data)


def test_keeps_verified_items_with_their_sources_and_removes_the_rest() -> None:
    shown, check = check_brief(brief(), SOURCES)

    assert [f["id"] for f in shown["about"]] == ["F1"]
    assert shown["about"][0]["source"]["url"] == "https://www.example.com/about"
    assert "source_id" not in shown["about"][0]
    assert shown["signals"][0]["date"] == "2026-10-01"
    assert check == {
        "verified": 2,
        "total": 4,
        "removed": [
            {"id": "F2", "reason": "quote not found in the source"},
            {"id": "F3", "reason": "cites a source this run didn't find"},
        ],
    }
    assert shown["fit"]["based_on"] == ["F1", "G1"]
    assert shown["fit"]["verdict"] == "strong"
    assert shown["website"] == "example.com"
    # F2 was part of the case: the reader is told, and the angle (which may name it) goes.
    assert shown["fit"]["explanation"] == f"Hiring engineers. {PARTLY_UNSUPPORTED}"
    assert shown["angle"] == ""


def test_quotes_match_by_words_ignoring_punctuation_and_markup() -> None:
    sources = {
        "S1": Source(
            id="S1",
            title="Example Co names a new CTO",
            url="https://www.linkedin.com/posts/x",
            domain="linkedin.com",
            published=None,
            text="🚀 Big news: **Jane Roe** joins Example Co as CTO! #hiring",
        )
    }
    fact = {"id": "F1", "text": "x", "quote": "Jane Roe joins Example Co as CTO", "source_id": "S1"}
    headline = {"id": "F3", "text": "x", "quote": "Example Co names a new CTO", "source_id": "S1"}
    partial = {"id": "F2", "text": "x", "quote": "Roe joins Example Co as C", "source_id": "S1"}
    _, check = check_brief(brief(about=[fact, partial, headline], signals=[]), sources)
    assert check["verified"] == 2  # the headline counts: the model sees titles
    assert check["removed"] == [{"id": "F2", "reason": "quote not found in the source"}]


def test_verdict_downgraded_when_its_evidence_is_removed() -> None:
    fit = {
        "explanation": "x",
        "based_on": ["F2"],
        "verdict": "strong",
        "ssi_services": ["Cloud services"],
    }
    shown, _ = check_brief(brief(fit=fit), SOURCES)
    assert shown["fit"]["verdict"] == "insufficient_evidence"
    assert shown["fit"]["ssi_services"] == []
    # The model's explanation and angle rest on the removed facts, so they aren't shown.
    assert shown["fit"]["explanation"] == UNSUPPORTED_FIT
    assert shown["angle"] == ""


def test_nothing_found_says_so_rather_than_blaming_the_check() -> None:
    fit = {
        "explanation": "Nothing public.",
        "based_on": [],
        "verdict": "insufficient_evidence",
        "ssi_services": [],
    }
    shown, check = check_brief(brief(about=[], signals=[], fit=fit), SOURCES)
    assert shown["fit"]["explanation"] == NOTHING_FOUND_FIT
    assert shown["fit"]["verdict"] == "insufficient_evidence"
    assert check["total"] == 0


def test_ids_are_kept_out_of_the_prose() -> None:
    fit = {
        "explanation": "A new CTO (G1, G2) and 14 stores (F1) point to growth (F1 and G1).",
        "based_on": ["F1", "G1"],
        "verdict": "possible",
        "ssi_services": ["Cloud services"],
    }
    gaps = [
        "Partnership details come from coverage (S5), not the company.",
        "Funding seen only in news [S2] (S2; S4).",
        "(S5) Leadership not found",
        "(S5)",  # nothing left: dropped, not shown as an empty line
    ]
    fact = {
        "id": "F1",
        "text": "It serves retailers [S1].",
        "quote": "helps 4,000 retailers",
        "source_id": "S1",
    }
    shown, _ = check_brief(
        brief(fit=fit, angle="Ask about the stores (F1).", gaps=gaps, about=[fact]), SOURCES
    )
    assert shown["fit"]["explanation"] == "A new CTO and 14 stores point to growth."
    assert shown["angle"] == "Ask about the stores."
    assert shown["about"][0]["text"] == "It serves retailers."
    assert shown["gaps"] == [
        "Partnership details come from coverage, not the company.",
        "Funding seen only in news.",
        "Leadership not found",
    ]


def test_gaps_are_capped() -> None:
    shown, _ = check_brief(brief(gaps=[f"Gap {n}" for n in range(10)]), SOURCES)
    assert shown["gaps"] == [f"Gap {n}" for n in range(MAX_GAPS)]


@pytest.mark.parametrize("cited", ["[S2]", "s2", " S2 "])
def test_source_ids_are_normalised(cited: str) -> None:
    signal = {
        "id": "G1",
        "kind": "funding",
        "text": "Raised a Series B.",
        "quote": "raised a Series B to hire 50 engineers",
        "source_id": cited,
    }
    _, check = check_brief(brief(signals=[signal]), SOURCES)
    assert {"id": "G1", "reason": "cites a source this run didn't find"} not in check["removed"]


def test_website_only_from_domains_seen_in_results() -> None:
    assert check_brief(brief(website="other.com"), SOURCES)[0]["website"] is None
    assert check_brief(brief(website="example.org"), SOURCES)[0]["website"] == "example.org"
    assert check_brief(brief(website="com"), SOURCES)[0]["website"] is None  # a bare suffix
    assert check_brief(brief(website=None), SOURCES)[0]["website"] is None


def test_empty_or_short_quote_is_removed() -> None:
    about = [
        {"id": "F1", "text": "x", "quote": "  ", "source_id": "S1"},
        {"id": "F2", "text": "x", "quote": "Example Co", "source_id": "S1"},  # in S1, too short
    ]
    shown, check = check_brief(brief(about=about, signals=[]), SOURCES)
    assert shown["about"] == [] and check["verified"] == 0
    assert {r["reason"] for r in check["removed"]} == {"quote too short to check"}


def test_repeated_ids_are_each_counted() -> None:
    fact = {"id": "F1", "text": "x", "quote": "helps 4,000 retailers", "source_id": "S1"}
    shown, check = check_brief(brief(about=[fact, fact], signals=[]), SOURCES)
    assert len(shown["about"]) == 2
    assert check["verified"] == check["total"] == 2
