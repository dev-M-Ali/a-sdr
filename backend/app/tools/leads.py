"""Hunter.io lead lookups for the Lead Finder (D-050, D-052; contract: docs/agents/lead-finder.md).

Hunter's Domain Search over plain HTTP, with no SDK. Each result is reduced right here to the
few fields the Lead Finder and the UI need. The address stays server-side (the cache) and is
**masked on the way out** unless `SHOW_FULL_EMAILS` is on (D-050): events and the outbox store the
true address, and `for_public` masks it in every response (the live stream, the replay, the outbox
API), so the toggle applies to old chats too. The Lead Finder's model never sees an address, and
nothing here logs one. A per-domain
cache (`lead_cache`) serves repeat lookups for free; only fresh Hunter calls count toward the
daily cap. Errors that make leads unavailable raise `LeadsUnavailableError`: the
Lead Finder turns that into `needs_input` (ask the user for an address), never a crashed run.
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Final, Protocol

import httpx2
from pydantic import SecretStr

logger = logging.getLogger("app.tools.leads")

HUNTER_URL: Final = "https://api.hunter.io/v2/domain-search"
REQUEST_TIMEOUT_S: Final = 10.0
# The free plan refuses `limit + offset` above 10 (Hunter's `pagination_error`).
MAX_FREE_OFFSET: Final = 10
CACHE_DAYS: Final = 30
# Hunter: 401 no valid key, 429 the plan's usage limit, 400 bad params. 403 is its rate limit.
UNAVAILABLE_STATUSES: Final = frozenset({400, 401, 429})
PERSON_WITHHELD: Final = 451  # Hunter won't process this person's data
MASK: Final = "•••"
_DOMAIN_RE: Final = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


class LeadsUnavailableError(RuntimeError):
    """Hunter can't serve lookups right now (bad key, out of credits, an outage)."""


class LeadsCapReachedError(RuntimeError):
    """Today's fresh-lookup cap is reached."""


def mask_email(address: str) -> str:
    """`jane.doe@formlabs.com` → `j•••@formlabs.com`. Anything malformed masks to empty."""
    local, at, domain = address.strip().partition("@")
    if not at or not local or "." not in domain:
        return ""
    return f"{local[0].lower()}{MASK}@{domain.lower()}"


_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def mask_addresses(text: str) -> str:
    """Every address in a free text masked, as in a timer's prompt: the agent may have copied it
    from a web page (a real person's, or one planted there), and chats are public."""
    return _ADDRESS.sub(lambda m: mask_email(m.group(0)), text)


def for_public(kind: str, data: dict[str, Any], *, show_full: bool) -> dict[str, Any]:
    """An event's data as it may leave the backend: leads' addresses masked unless the owner's
    SHOW_FULL_EMAILS toggle is on. Stored data is never changed, so the toggle applies to every
    chat and outbox entry, old ones included. Addresses the user typed are left as typed; a
    timer's prompt is the agent's text, so it is masked (the bell masks it too)."""
    if show_full:
        return data
    if kind == "timer":
        return {**data, "prompt": mask_addresses(str(data.get("prompt", "")))}
    if kind == "user_message" and data.get("scheduled"):
        return {**data, "text": mask_addresses(str(data.get("text", "")))}
    if kind == "leads":
        contacts = [{**c, "email": mask_email(str(c.get("email", "")))} for c in data["contacts"]]
        return {**data, "contacts": contacts}
    if kind == "email" and data.get("email", {}).get("from_lead"):
        email = data["email"]
        return {**data, "email": {**email, "to_email": mask_email(email["to_email"])}}
    return data


def clean_domain(value: str) -> str | None:
    """A bare, lower-case domain (`formlabs.com`) from a domain or URL, or None."""
    text = value.strip().lower()
    text = re.sub(r"^[a-z]+://", "", text).split("/")[0].split(":")[0]
    text = text.removeprefix("www.")
    return text if _DOMAIN_RE.match(text) else None


def _text(value: object, limit: int = 120) -> str:
    return " ".join(str(value).split())[:limit] if isinstance(value, str) else ""


def reduce_email(item: object) -> dict[str, Any] | None:
    """Keeps only what the Lead Finder and the UI need (phone, LinkedIn and Hunter's sources are
    dropped). A candidate without a first name, last name, position or address is skipped."""
    if not isinstance(item, dict):
        return None
    first, last = _text(item.get("first_name"), 60), _text(item.get("last_name"), 60)
    position = _text(item.get("position"))
    value = item.get("value")
    email = value.strip().lower() if isinstance(value, str) and mask_email(value) else ""
    if not (first and last and position and email):
        return None
    verification = item.get("verification")
    status = verification.get("status") if isinstance(verification, dict) else None
    confidence = item.get("confidence")
    return {
        "first_name": first,
        "last_name": last,
        "position": position,
        "seniority": _text(item.get("seniority"), 40),
        "department": _text(item.get("department"), 40),
        "confidence": confidence if isinstance(confidence, int) else None,
        "verification_status": _text(status, 20) or "unknown",
        "email": email,  # the true address; masked on the way out (`for_public`)
    }


@dataclass(frozen=True)
class Batch:
    contacts: list[dict[str, Any]]  # reduced
    returned: int  # how many emails Hunter returned (skipped ones included), for paging


class Hunter:
    """Hunter's Domain Search, decision-makers only, personal addresses only."""

    def __init__(
        self,
        api_key: SecretStr,
        *,
        transport: httpx2.AsyncBaseTransport | None = None,
        retry_delay_s: float = 1.0,
    ) -> None:
        self._api_key = api_key
        self._transport = transport
        self._retry_delay_s = retry_delay_s

    async def domain_search(
        self, domain: str, *, limit: int, offset: int, departments: str = ""
    ) -> Batch:
        params: dict[str, str | int] = {
            "domain": domain,
            "decision_maker": "true",
            "type": "personal",
            "limit": limit,
            "offset": offset,
        }
        if departments:
            params["department"] = departments
        # In a header, never the URL, so the key can't reach a log line.
        headers = {"X-API-KEY": self._api_key.get_secret_value()}
        failure = ""
        for attempt in range(2):
            if attempt:
                await asyncio.sleep(self._retry_delay_s)
            try:
                async with httpx2.AsyncClient(
                    transport=self._transport, timeout=REQUEST_TIMEOUT_S
                ) as client:
                    response = await client.get(HUNTER_URL, params=params, headers=headers)
            except httpx2.TransportError as exc:  # a network error or a timeout
                failure = type(exc).__name__
                continue
            status = response.status_code
            if status in UNAVAILABLE_STATUSES:
                raise LeadsUnavailableError(f"Hunter returned {status}")
            if status == PERSON_WITHHELD:
                # Hunter won't process this company's people: cache it as done, so no run
                # spends more lookups on it.
                return Batch(contacts=[], returned=0)
            if response.is_success:
                logger.info(
                    "Hunter domain search: %s credits used",
                    response.headers.get("X-Credits-Used", "?"),
                )
                return _batch(response)
            failure = f"Hunter returned {status}"  # 403 (rate limit) or a 5xx: retry once
        raise LeadsUnavailableError(failure)


def _batch(response: httpx2.Response) -> Batch:
    try:
        payload = response.json()
    except ValueError as exc:
        raise LeadsUnavailableError("Hunter returned a body that isn't JSON") from exc
    data = payload.get("data") if isinstance(payload, dict) else None
    emails = data.get("emails") if isinstance(data, dict) else None
    if not isinstance(emails, list):
        return Batch(contacts=[], returned=0)
    contacts = [c for c in (reduce_email(item) for item in emails) if c is not None]
    return Batch(contacts=contacts, returned=len(emails))


class LeadStore(Protocol):
    """The database calls the lookups need (`app.db.Database` provides them)."""

    async def get_lead_cache(self, domain: str, *, max_age_days: int) -> dict[str, Any] | None: ...
    async def save_lead_cache(
        self, domain: str, *, contacts: list[dict[str, Any]], next_offset: int, exhausted: bool
    ) -> None: ...
    async def count_lead_lookups_since(self, hours: float) -> int: ...


@dataclass(frozen=True)
class Lookup:
    contacts: list[dict[str, Any]]  # the requested slice (addresses not yet masked)
    cached: bool  # served without a Hunter call


@dataclass
class Leads:
    """What a run needs to look up leads: the client, the store and the caps, from Settings."""

    hunter: Hunter
    store: LeadStore
    per_company: int  # LEADS_PER_COMPANY: candidates per lookup and verified contacts wanted
    retries: int  # LEAD_RETRIES: extra lookups after the first
    per_day: int  # LEAD_LOOKUPS_PER_DAY: fresh Hunter calls a day
    # LEAD_DEPARTMENTS: Hunter's department filter beside decision_maker=true; "it,executive"
    # finds technology buyers (CTO, CIO, CEO) rather than, say, investor relations.
    departments: str = ""
    # Reading the cache, counting and calling hold this lock, so two runs on the same new domain
    # make one Hunter call, and parallel calls can't all pass the daily cap.
    admission: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def max_lookups(self) -> int:
        return 1 + self.retries

    @property
    def batch(self) -> int:
        """Candidates per Hunter call: every one a run may check. Hunter charges a credit per
        call, not per email (checked live 2026-11-29), so one call serves the whole run."""
        return self.per_company * self.max_lookups

    async def lookup(self, domain: str, *, start: int) -> Lookup:
        """Candidates `start … start + per_company - 1` for the domain, cached when possible.
        Raises `LeadsCapReachedError` or `LeadsUnavailableError`."""
        end = start + self.per_company
        # The filter is part of the cache key, so changing it in Render never serves old results.
        key = f"{domain}|{self.departments}" if self.departments else domain
        async with self.admission:
            row = await self.store.get_lead_cache(key, max_age_days=CACHE_DAYS)
            contacts: list[dict[str, Any]] = list(row["contacts"]) if row else []
            next_offset: int = row["next_offset"] if row else 0
            exhausted: bool = bool(row["exhausted"]) if row else False
            if len(contacts) >= end or exhausted or next_offset >= MAX_FREE_OFFSET:
                return Lookup(contacts=contacts[start:end], cached=True)
            if await self.store.count_lead_lookups_since(24) >= self.per_day:
                raise LeadsCapReachedError(domain)
            limit = min(self.batch, MAX_FREE_OFFSET - next_offset)
            batch = await self.hunter.domain_search(
                domain, limit=limit, offset=next_offset, departments=self.departments
            )
            contacts += batch.contacts
            next_offset += batch.returned
            exhausted = batch.returned < limit or next_offset >= MAX_FREE_OFFSET
            await self.store.save_lead_cache(
                key, contacts=contacts, next_offset=next_offset, exhausted=exhausted
            )
            return Lookup(contacts=contacts[start:end], cached=False)
