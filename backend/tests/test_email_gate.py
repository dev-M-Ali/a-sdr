"""The code gate on Emailer drafts: plain rules, no model."""

from app.checks.email_gate import check_draft, find_emails

FACTS = {"G1": "Acme opened a plant in Ohio. Acme opened its 3 new plants in Ohio in 2026"}
SSI = "SSI has 30 years in business."
BODY = (
    "Hi Sam,\n\nCongratulations on opening the new plants in Ohio this year. Expansions like "
    "that usually bring a wave of software work, from planning tools to the data platforms that "
    "keep several sites in step.\n\nSSI builds this kind of software for manufacturers, with "
    "dedicated teams that can start quickly beside your own engineers.\n\nWould a 20-minute call "
    "next week be useful to see whether we could help?"
)


def issues(
    subject: str = "Your Ohio plants", body: str = BODY, uses: list[str] | None = None
) -> list[str]:
    return check_draft(subject, body, ["G1"] if uses is None else uses, FACTS, SSI)


def test_a_good_draft_passes() -> None:
    assert issues() == []


def test_length_rules() -> None:
    assert any("subject" in i for i in issues(subject="Hi"))
    assert any("words" in i for i in issues(body="Hi Sam, short."))
    assert any("words" in i for i in issues(body=BODY + " word" * 200))


def test_links_addresses_and_placeholders_are_refused() -> None:
    assert any("link" in i for i in issues(body=BODY + " See https://ssi.example"))
    assert any("link" in i for i in issues(body=BODY + " See www.ssi.example"))
    assert any("address" in i for i in issues(body=BODY + " Reach me at me@ssi.example."))
    assert any("[Name]" in i for i in issues(body=BODY.replace("Sam", "[Name]")))
    assert any("{{" in i for i in issues(body=BODY + " {{company}}"))


def test_banned_phrases() -> None:
    found = issues(body="I hope this email finds you well. " + BODY)
    assert any("i hope this email finds you well" in i for i in found)


def test_uses_must_cite_existing_facts() -> None:
    assert any("aren't in the brief" in i for i in issues(uses=["G1", "F9"]))
    assert any("at least one" in i for i in issues(uses=[]))


def test_numbers_must_come_from_a_cited_fact_or_the_profile() -> None:
    assert issues(body=BODY.replace("the new plants", "the 3 new plants")) == []
    assert issues(body=BODY + " SSI has 30 years in business.") == []
    invented = issues(body=BODY.replace("this year", "this year, growing 40%"))
    assert any("40" in i for i in invented)
    # A number from a fact the email doesn't cite doesn't count.
    assert any("3" in i for i in issues(body=BODY.replace("the new", "the 3 new"), uses=[]))


def test_the_meeting_length_is_allowed() -> None:
    assert issues(body=BODY.replace("20-minute", "15 minute")) == []


def test_find_emails_lowercases() -> None:
    assert find_emails(["Write to Sam.Taylor@Example.com please", "no address"]) == {
        "sam.taylor@example.com"
    }


def test_shared_text_rules_for_win_points() -> None:
    from app.checks.email_gate import text_issues, unbacked_numbers

    assert text_issues("Smart Pods add capacity fast.") == []
    assert len(text_issues("See www.example.com or mail a@b.com; a game-changer.")) == 3
    assert unbacked_numbers("30 years and a 20-minute call", "about 30 years") == []
    assert unbacked_numbers("50,000 engineers", "30 years") == ["50,000"]


def test_follow_up_rules_apply_only_with_a_thread() -> None:
    thread = "Your Ohio plants\nAn earlier email about the 3 new plants."
    short = "Hi Sam,\n\nA quick follow-up on my note about your 3 new plants. " + "word " * 20
    # A first touch: 50 words and a cited fact.
    first = check_draft("Your Ohio plants", short, [], FACTS, SSI)
    assert any("words" in i for i in first) and any("at least one" in i for i in first)
    # A follow-up: 30 words, no fact needed, the thread's numbers count as backed, "Re: " fits.
    subject = "Re: " + "x" * 90
    assert check_draft(subject, short, [], FACTS, SSI, thread=thread) == []
    # No brief at all: nothing to cite, so the rule doesn't apply.
    assert not any("at least one" in i for i in check_draft("Hello", BODY, [], {}, SSI + " 3"))
