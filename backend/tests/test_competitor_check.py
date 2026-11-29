"""The competitor check (M4, D-053): code only, no model."""

from typing import Any

from app.agents.battlecard import CompetitorAnalysis
from app.checks.competitors import check_battlecard, is_own_domain, is_ssi, names_firm
from app.tools.web_search import Source


def source(sid: str, url: str, text: str, title: str = "A page") -> Source:
    from app.tools.web_search import domain_of

    return Source(id=sid, title=title, url=url, domain=domain_of(url), published=None, text=text)


SOURCES = {
    # A listicle naming two firms: a quote about one can't stand for the other.
    "S1": source(
        "S1",
        "https://www.clutch.co/top-retail",
        "Endava builds commerce platforms for retailers across Europe. "
        "Globant opened a new studio in Madrid this year.",
        title="Top retail software firms",
    ),
    # The rival's own site: its pages count even when a quote doesn't repeat the name.
    "S2": source(
        "S2",
        "https://www.endava.com/about",
        "We deliver agile engineering with nearshore teams in Romania and Colombia.",
    ),
}
P3 = "P3"  # the Smart Pods line of SSI's profile


def fact(fid: str, quote: str, sid: str = "S1", text: str = "A neutral fact.") -> dict[str, Any]:
    return {"id": fid, "text": text, "quote": quote, "source_id": sid}


def card(
    competitors: list[dict[str, Any]] | None = None,
    win_points: list[dict[str, Any]] | None = None,
    gaps: list[str] | None = None,
) -> CompetitorAnalysis:
    return CompetitorAnalysis.model_validate(
        {
            "competitors": competitors
            if competitors is not None
            else [
                {
                    "name": "Endava",
                    "website": "endava.com",
                    "facts": [fact("C1", "Endava builds commerce platforms for retailers")],
                }
            ],
            "win_points": win_points
            if win_points is not None
            else [
                {
                    "id": "W1",
                    "text": "SSI's Smart Pods add a dedicated team beside your engineers.",
                    "ssi_basis": [P3],
                }
            ],
            "gaps": gaps or [],
        }
    )


def check(c: CompetitorAnalysis, named: list[str] | None = None) -> Any:
    return check_battlecard(c, SOURCES, prospect="Gymshark", named=named or [])


def test_a_good_battlecard_passes() -> None:
    shown, result, issues = check(card())
    assert issues == []
    assert result == {"verified": 1, "total": 1, "removed": [], "dropped": []}
    rival = shown["competitors"][0]
    assert rival["name"] == "Endava" and rival["origin"] == "found"
    assert rival["website"] == "endava.com"
    assert rival["facts"][0]["source"]["url"] == "https://www.clutch.co/top-retail"
    assert shown["win_points"][0]["id"] == "W1"
    assert "Smart Pods" in shown["win_points"][0]["basis"][0]
    assert shown["prospect"] == "Gymshark"


def test_a_real_quote_about_another_firm_on_a_listicle_is_removed() -> None:
    c = card(
        competitors=[
            {
                "name": "Endava",
                "website": None,
                "facts": [
                    fact("C1", "Globant opened a new studio in Madrid"),
                    fact("C2", "Endava builds commerce platforms for retailers"),
                ],
            }
        ]
    )
    shown, result, _ = check(c)
    assert [f["id"] for f in shown["competitors"][0]["facts"]] == ["C2"]
    assert result["removed"] == [{"id": "C1", "reason": "quote doesn't name the firm"}]


def test_the_rivals_own_site_counts_but_the_models_website_never_does() -> None:
    own = card(
        competitors=[
            {
                "name": "Endava",
                "website": None,
                "facts": [fact("C1", "agile engineering with nearshore teams", sid="S2")],
            }
        ]
    )
    assert check(own)[0]["competitors"][0]["facts"][0]["id"] == "C1"
    # The model says Globant's site is clutch.co: the directory's text still doesn't count as
    # Globant's own words unless the quote names it, and the website is dropped.
    wrong = card(
        competitors=[
            {
                "name": "Globant",
                "website": "clutch.co",
                "facts": [
                    fact("C1", "Endava builds commerce platforms for retailers"),
                    fact("C2", "Globant opened a new studio in Madrid"),
                ],
            }
        ]
    )
    rival = check(wrong)[0]["competitors"][0]
    assert rival["website"] is None
    assert [f["id"] for f in rival["facts"]] == ["C2"]


def test_misquotes_and_unknown_sources_are_removed() -> None:
    c = card(
        competitors=[
            {
                "name": "Endava",
                "website": None,
                "facts": [
                    fact("C1", "Endava builds banking platforms for retailers"),
                    fact("C2", "Endava builds commerce platforms for retailers", sid="S9"),
                ],
            }
        ]
    )
    shown, result, issues = check(c)
    assert shown["competitors"] == []
    reasons = {r["id"]: r["reason"] for r in result["removed"]}
    assert reasons == {
        "C1": "quote not found in the source",
        "C2": "cites a source this run didn't find",
    }
    assert result["dropped"] == [{"id": "Endava", "reason": "no fact passed the check"}]
    assert issues and "No competitor" in issues[0]


def test_ssi_and_the_prospect_are_never_rivals() -> None:
    c = card(
        competitors=[
            {"name": "Strategic Systems International", "website": None, "facts": []},
            {"name": "Gymshark Ltd", "website": None, "facts": []},
            {
                "name": "Endava",
                "website": None,
                "facts": [fact("C1", "Endava builds commerce platforms for retailers")],
            },
        ]
    )
    shown, result, _ = check(c)
    assert [r["name"] for r in shown["competitors"]] == ["Endava"]
    assert [r["id"] for r in result["dropped"]] == [
        "Strategic Systems International",
        "Gymshark Ltd",
    ]


def test_win_points_must_cite_the_profile_and_pass_the_text_rules() -> None:
    good = {"id": "W9", "text": "SSI's Smart Pods add a dedicated team (P3).", "ssi_basis": ["p3"]}
    bad = [
        {"id": "W1", "text": "We add a team beside your engineers.", "ssi_basis": ["P99"]},
        {"id": "W2", "text": "Unlike Endava, SSI adds Smart Pods.", "ssi_basis": [P3]},
        {"id": "W3", "text": "SSI's Smart Pods ship 3x faster.", "ssi_basis": [P3]},
        {"id": "W4", "text": "See www.ssi.example for Smart Pods.", "ssi_basis": [P3]},
        {"id": "W5", "text": "Smart Pods help. They start fast.", "ssi_basis": [P3]},
    ]
    shown, result, _ = check(card(win_points=[*bad, good]))
    reasons = [r["reason"] for r in result["dropped"]]
    assert reasons == [
        "cites no SSI profile line",
        "names a competitor",
        "has a number its profile lines don't back",
        "has a link, an address or a banned phrase",
        "longer than one short sentence",
    ]
    # Kept points are renumbered from W1, with ids stripped from the prose.
    assert shown["win_points"] == [
        {
            "id": "W1",
            "text": "SSI's Smart Pods add a dedicated team.",
            "basis": shown["win_points"][0]["basis"],
        }
    ]


def test_named_rivals_must_be_covered_or_explained() -> None:
    _, _, issues = check(card(), named=["Globant"])
    assert issues and "Globant" in issues[0]
    _, _, issues = check(
        card(gaps=["No public information found on Globant's retail work"]), named=["Globant"]
    )
    assert issues == []
    shown, _, issues = check(card(), named=["Endava"])
    assert issues == [] and shown["competitors"][0]["origin"] == "named"


def test_name_matching_ignores_generic_words() -> None:
    assert names_firm("EPAM Systems won a deal", "EPAM")
    assert names_firm("EPAM won a deal", "EPAM Systems")
    assert not names_firm("Other systems won a deal", "EPAM Systems")
    assert is_own_domain("www.epam.com", "EPAM Systems")
    assert is_own_domain("sciencesoft.com", "ScienceSoft")
    assert not is_own_domain("clutch.co", "Globant")


def test_a_common_word_in_a_rivals_name_doesnt_count_as_naming_it() -> None:
    # Eval 15/16 (2026-11-29): "data engineering teams" was read as naming Brightlane
    # Engineering, so every email and win point was rejected.
    assert not names_firm("SSI adds data engineering teams", "Brightlane Engineering")
    assert names_firm("Unlike Brightlane, SSI ...", "Brightlane Engineering")
    assert not names_firm("Our cloud and data work", "Northern Cloud Data")
    assert names_firm("Northern runs pods", "Northern Cloud Data")
    # A name made only of common words counts only as the whole name.
    assert not names_firm("Our systems are limited to", "Systems Limited")
    assert names_firm("Systems Limited won a deal", "Systems Limited")


def test_a_firm_named_with_everyday_words_is_named_only_by_its_name() -> None:
    # Independent review (M4-T8): first-word matching read "in the future" as naming Future
    # Processing and "keep in mind" as naming Software Mind, so good emails failed the gate.
    assert not names_firm("Plan for the future of your platform", "Future Processing")
    assert names_firm("Unlike Future Processing, SSI ...", "Future Processing")
    assert not names_firm("Keep in mind that SSI ...", "Software Mind")
    assert names_firm("Mind and SSI both offer pods", "Software Mind")
    assert names_firm("Software Mind won a deal", "Software Mind")
    assert names_firm("endava won a deal", "Endava")


def test_only_ssi_itself_is_dropped_as_ssi() -> None:
    assert is_ssi("SSI")
    assert is_ssi("Strategic Systems International")
    assert not is_ssi("Strategic Consulting Group")
