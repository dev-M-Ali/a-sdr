"""A stand-in for Tavily's search API (an httpx2 MockTransport): tests never call Tavily."""

import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx2
from pydantic import SecretStr

from app.tools.web_search import Tavily, WebSearch

# Deliberately not shaped like a real key, so the secret scan stays clean.
FAKE_TAVILY_KEY = "fake-tavily-key-0123456789"


def result(
    n: int,
    *,
    url: str | None = None,
    content: str | None = None,
    published: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "title": title or f"Result {n}",
        "url": url or f"https://www.site{n}.example/page",
        "content": content or f"Site {n} says something useful about Example Co.",
        "score": 0.9,
    }
    if published is not None:
        item["published_date"] = published
    return item


def found(*results: dict[str, Any]) -> httpx2.Response:
    return httpx2.Response(200, json={"query": "q", "results": list(results)})


class FakeTavily:
    """Answers with the given responses in order (the last one repeats) and records each
    request. An exception in the list is raised instead, like a network error."""

    def __init__(self, *responses: httpx2.Response | Exception) -> None:
        self.responses = list(responses) or [found(result(1))]
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        answer = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(answer, Exception):
            raise answer
        # A fresh copy each time, so a repeated answer is never an already-read response.
        return httpx2.Response(answer.status_code, headers=answer.headers, content=answer.content)

    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(request.content) for request in self.requests]


def make_search(
    fake: FakeTavily | None = None,
    *,
    per_run: int = 4,
    per_day: int = 30,
    today: Callable[[], Awaitable[int]] | None = None,
) -> WebSearch:
    async def none_today() -> int:
        return 0

    return WebSearch(
        tavily=Tavily(
            SecretStr(FAKE_TAVILY_KEY),
            transport=httpx2.MockTransport(fake or FakeTavily()),
            retry_delay_s=0,
        ),
        max_per_run=per_run,
        per_day=per_day,
        searches_today=today or none_today,
    )
