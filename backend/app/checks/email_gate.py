"""The code gate on every Emailer draft (contract: docs/agents/emailer.md, "Quality check").

Plain rules, no model: each returns an issue the Emailer can fix. Run as the Emailer's output
validator, so a failing draft goes back to it with the issues (Pydantic AI's retry).
"""

import re
from collections.abc import Iterable
from typing import Final

CHECKS_PASSED: Final = "length, no links, no placeholders, facts cited"
MIN_SUBJECT, MAX_SUBJECT = 3, 90
MIN_WORDS, MAX_WORDS = 50, 180
MIN_WORDS_IN_THREAD = 30  # a follow-up is shorter (M5, D-055)
REPLY_PREFIX: Final = "re: "  # a reply's subject gets these 4 characters on top

_URL = re.compile(r"https?://|www\.", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PLACEHOLDER = re.compile(r"\[[^\]]*\]|\{\{|\}\}|<[^>]+>|\byour name\b", re.IGNORECASE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_MEETING_LENGTH = re.compile(r"\b\d+[- ]?(?:minutes?|mins?)\b", re.IGNORECASE)  # "a 20-minute call"
BANNED: Final = (
    "delve",
    "landscape",
    "cutting-edge",
    "game-changer",
    "game changer",
    "it's worth noting",
    "revolutionize",
    "synergy",
    "i hope this email finds you well",
    "i hope this finds you well",
    "touch base",
    "circle back",
    "just checking in",
)


def find_emails(texts: Iterable[str]) -> set[str]:
    """Every email address in the texts, lower-cased."""
    return {match.lower() for text in texts for match in _EMAIL.findall(text)}


def text_issues(text: str) -> list[str]:
    """The link, address and banned-phrase rules, shared with the competitor check's win points."""
    issues: list[str] = []
    if _URL.search(text):
        issues.append("Remove every link: the email must contain no URL.")
    if _EMAIL.search(text):
        issues.append("Remove the email address from the text: code adds the recipient.")
    lowered = text.lower()
    banned = [phrase for phrase in BANNED if phrase in lowered]
    if banned:
        issues.append("Drop these phrases: " + ", ".join(f'"{p}"' for p in banned) + ".")
    return issues


def unbacked_numbers(text: str, allowed: str) -> list[str]:
    """Numbers in `text` (meeting lengths aside) that don't appear in `allowed`, sorted."""
    allowed_numbers = {n.replace(",", "") for n in _NUMBER.findall(allowed)}
    return sorted(
        {
            n
            for n in _NUMBER.findall(_MEETING_LENGTH.sub("", text))
            if n.replace(",", "") not in allowed_numbers
        }
    )


def check_draft(
    subject: str,
    body: str,
    uses: list[str],
    facts: dict[str, str],
    ssi: str,
    wins: dict[str, str] | None = None,
    thread: str = "",
) -> list[str]:
    """The issues with a draft (empty when it passes).

    `facts` maps each brief fact or signal id to its text and quote; `ssi` is the SSI profile;
    `wins` maps each chosen win point id (D-049) to its text and profile lines; `thread` is the
    earlier emails to this recipient (M5), empty for a first touch. Numbers in the body must
    appear in a cited fact or win point, the profile or the thread, so no metric is invented.
    """
    issues: list[str] = []
    subject = subject.strip()
    longest = MAX_SUBJECT + (len(REPLY_PREFIX) if subject.lower().startswith(REPLY_PREFIX) else 0)
    if not MIN_SUBJECT <= len(subject) <= longest:
        issues.append(f"The subject must be {MIN_SUBJECT} to {MAX_SUBJECT} characters.")
    words = len(body.split())
    fewest = MIN_WORDS_IN_THREAD if thread else MIN_WORDS
    if not fewest <= words <= MAX_WORDS:
        issues.append(f"The body has {words} words; keep it between {fewest} and {MAX_WORDS}.")
    text = f"{subject}\n{body}"
    issues.extend(text_issues(text))
    placeholder = _PLACEHOLDER.search(text)
    if placeholder:
        issues.append(f'Replace the placeholder "{placeholder.group(0)}" with real words.')
    wins = wins or {}
    unknown = [fact_id for fact_id in uses if fact_id not in facts and fact_id not in wins]
    if unknown:
        issues.append("These ids aren't in the brief: " + ", ".join(unknown) + ".")
    # A first touch with a brief opens on a checked fact; a follow-up refers to the thread.
    if facts and not thread and not any(fact_id in facts for fact_id in uses):
        issues.append("Cite in uses at least one brief fact or signal the email relies on.")
    cited = [facts.get(f) or wins.get(f) or "" for f in uses]
    allowed = " ".join([ssi, thread, *cited])
    invented = unbacked_numbers(text, allowed)
    if invented:
        issues.append(
            "These numbers aren't in the facts you cited: "
            + ", ".join(invented)
            + ". Remove them, or cite the fact that has them."
        )
    return issues
