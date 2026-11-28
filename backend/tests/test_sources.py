"""Source check (M1's code check step)."""

from typing import Any

from app.agents.brief import ProspectBrief
from app.agents.main_agent import Source
from app.checks.sources import UNSUPPORTED_FIT, check_brief, domain_of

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


def test_domain_of() -> None:
    assert domain_of("https://www.Example.com/path") == "example.com"
    assert domain_of("www.example.com") == "example.com"
    assert domain_of("sub.example.com") == "sub.example.com"
