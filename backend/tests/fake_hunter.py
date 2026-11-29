"""A stand-in for Hunter's Domain Search (an httpx2 MockTransport): tests never call Hunter."""

from typing import Any

import httpx2
from pydantic import SecretStr

from app.tools.leads import Hunter, Leads, LeadStore

# Deliberately not shaped like a real key (40 hex characters), so the secret scan stays clean.
FAKE_HUNTER_KEY = "fake-hunter-key-0123456789"


def person(
    first: str = "Jane",
    last: str = "Doe",
    position: str = "Chief Technology Officer",
    email: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    return {
        "value": email or f"{first.lower()}.{last.lower()}@formlabs.com",
        "type": "personal",
        "confidence": 94,
        "first_name": first,
        "last_name": last,
        "position": position,
        "seniority": "executive",
        "department": "executive",
        "decision_maker": True,
        "linkedin": "https://www.linkedin.com/in/someone",
        "phone_number": "+1 555 0100",
        "verification": {"date": "2026-11-01", "status": "valid"},
        "sources": [{"domain": "formlabs.com", "uri": "https://formlabs.com/team"}],
        **extra,
    }


def found(*emails: dict[str, Any]) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={"data": {"domain": "formlabs.com", "emails": list(emails)}, "meta": {}},
        headers={"X-Credits-Used": str(len(emails))},
    )


class FakeHunter:
    """Answers with the given responses in order (the last one repeats) and records each
    request. An exception in the list is raised instead, like a network error."""

    def __init__(self, *responses: httpx2.Response | Exception) -> None:
        self.responses = list(responses) or [found(person())]
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        answer = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(answer, Exception):
            raise answer
        return httpx2.Response(answer.status_code, headers=answer.headers, content=answer.content)


def make_leads(
    store: LeadStore,
    fake: FakeHunter | None = None,
    *,
    per_company: int = 1,
    retries: int = 2,
    per_day: int = 3,
    show_full_emails: bool = False,
    departments: str = "it,executive",
) -> Leads:
    return Leads(
        hunter=Hunter(
            SecretStr(FAKE_HUNTER_KEY),
            transport=httpx2.MockTransport(fake or FakeHunter()),
            retry_delay_s=0,
        ),
        store=store,
        per_company=per_company,
        retries=retries,
        per_day=per_day,
        show_full_emails=show_full_emails,
        departments=departments,
    )
