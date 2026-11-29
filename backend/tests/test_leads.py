"""Hunter lead lookups (D-050): Hunter stubbed, no live calls; addresses masked on the way out."""

import asyncio
import json
import logging
from typing import Any

import httpx2
import pytest

from app.tools.leads import (
    LeadsCapReachedError,
    LeadsUnavailableError,
    clean_domain,
    for_public,
    mask_email,
)
from tests.fake_db import FakeDatabase
from tests.fake_hunter import FAKE_HUNTER_KEY, FakeHunter, found, make_leads, person


def test_mask_email() -> None:
    assert mask_email("Jane.Doe@FormLabs.com") == "j•••@formlabs.com"
    assert mask_email("not-an-email") == ""
    assert mask_email("@formlabs.com") == ""


def test_clean_domain() -> None:
    assert clean_domain("https://www.Formlabs.com/about") == "formlabs.com"
    assert clean_domain("formlabs.com") == "formlabs.com"
    assert clean_domain("not a domain") is None
    assert clean_domain("localhost") is None


@pytest.mark.anyio
async def test_lookup_sends_decision_maker_query_with_header_auth() -> None:
    fake = FakeHunter()
    leads = make_leads(FakeDatabase(), fake)
    lookup = await leads.lookup("formlabs.com", start=0)
    request = fake.requests[0]
    # One call fetches every candidate the run may check (1 + LEAD_RETRIES): one credit.
    assert dict(request.url.params) == {
        "domain": "formlabs.com",
        "decision_maker": "true",
        "type": "personal",
        "limit": "3",
        "offset": "0",
        "department": "it,executive",
    }
    assert request.headers["X-API-KEY"] == FAKE_HUNTER_KEY
    assert FAKE_HUNTER_KEY not in str(request.url)
    assert lookup.cached is False
    assert lookup.contacts == [
        {
            "first_name": "Jane",
            "last_name": "Doe",
            "position": "Chief Technology Officer",
            "seniority": "executive",
            "department": "executive",
            "confidence": 94,
            "verification_status": "valid",
            "email": "jane.doe@formlabs.com",
        }
    ]


def test_leads_addresses_are_masked_on_the_way_out_unless_the_toggle_is_on() -> None:
    leads: dict[str, Any] = {
        "company": "Formlabs",
        "contacts": [{"id": "L1", "email": "jane.doe@formlabs.com"}],
    }
    masked = for_public("leads", leads, show_full=False)
    assert masked["contacts"][0]["email"] == "j•••@formlabs.com"
    assert leads["contacts"][0]["email"] == "jane.doe@formlabs.com"  # stored data unchanged
    assert for_public("leads", leads, show_full=True) is leads

    lead_email = {"email": {"to_email": "jane.doe@formlabs.com", "from_lead": True}}
    assert for_public("email", lead_email, show_full=False)["email"]["to_email"] == (
        "j•••@formlabs.com"
    )
    typed = {"email": {"to_email": "sam@example.com"}}  # the user's own, left as typed
    assert for_public("email", typed, show_full=False) is typed

    # A timer's prompt and its scheduled message are the agent's text: masked (M5-T9).
    timer = {"label": "Follow-up", "prompt": "Email jane.doe@formlabs.com again"}
    assert for_public("timer", timer, show_full=False)["prompt"] == (
        "Email j•••@formlabs.com again"
    )
    note = {"text": "Email jane.doe@formlabs.com again", "scheduled": {"timer_id": "t"}}
    assert for_public("user_message", note, show_full=False)["text"] == (
        "Email j•••@formlabs.com again"
    )
    said = {"text": "Email sam@example.com"}  # the user's own message, left as typed
    assert for_public("user_message", said, show_full=False) is said
    assert for_public("timer", timer, show_full=True) is timer


@pytest.mark.anyio
async def test_extra_personal_fields_are_dropped_and_no_address_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    db = FakeDatabase()
    caplog.set_level(logging.DEBUG)
    lookup = await make_leads(db, FakeHunter()).lookup("formlabs.com", start=0)
    for text in (json.dumps(lookup.contacts), json.dumps(db.lead_cache)):
        assert "linkedin" not in text
        assert "phone" not in text and "+1 555 0100" not in text  # a timestamp can hold 555
    assert "jane.doe@" not in caplog.text


@pytest.mark.anyio
async def test_candidates_without_name_or_position_are_skipped_but_paging_counts_them() -> None:
    db = FakeDatabase()
    fake = FakeHunter(found(person(position="")), found(person("Sam", "Lee")))
    leads = make_leads(db, fake, retries=0)  # one candidate per call, to show the paging
    assert (await leads.lookup("formlabs.com", start=0)).contacts == []
    second = await leads.lookup("formlabs.com", start=0)
    assert [c["first_name"] for c in second.contacts] == ["Sam"]
    assert dict(fake.requests[1].url.params)["offset"] == "1"


@pytest.mark.anyio
async def test_cache_serves_repeat_lookups_and_pages_past_them() -> None:
    db = FakeDatabase()
    fake = FakeHunter(found(person()), found(person("Sam", "Lee")))
    leads = make_leads(db, fake, retries=0)
    await leads.lookup("formlabs.com", start=0)
    again = await leads.lookup("formlabs.com", start=0)
    assert again.cached and len(fake.requests) == 1
    second = await leads.lookup("formlabs.com", start=1)
    assert not second.cached and second.contacts[0]["first_name"] == "Sam"
    assert dict(fake.requests[1].url.params)["offset"] == "1"
    assert len(db.lead_lookups) == 2  # only fresh calls are counted


@pytest.mark.anyio
async def test_empty_result_is_cached_so_the_domain_is_not_called_again() -> None:
    fake = FakeHunter(found())
    leads = make_leads(FakeDatabase(), fake)
    assert (await leads.lookup("nobody.example", start=0)).contacts == []
    assert (await leads.lookup("nobody.example", start=0)).cached
    assert len(fake.requests) == 1


@pytest.mark.anyio
async def test_cache_expires() -> None:
    db = FakeDatabase()
    fake = FakeHunter()
    leads = make_leads(db, fake)
    await leads.lookup("formlabs.com", start=0)
    db.lead_cache["formlabs.com|it,executive"]["fetched_at"] -= 31 * 86400
    assert not (await leads.lookup("formlabs.com", start=0)).cached
    assert len(fake.requests) == 2


@pytest.mark.anyio
async def test_paging_stops_at_the_free_plan_limit() -> None:
    db = FakeDatabase()
    key = "formlabs.com|it,executive"
    await db.save_lead_cache(key, contacts=[], next_offset=10, exhausted=False)
    fake = FakeHunter()
    lookup = await make_leads(db, fake).lookup("formlabs.com", start=0)
    assert lookup.cached and lookup.contacts == [] and not fake.requests


@pytest.mark.anyio
async def test_daily_cap_counts_fresh_calls_only() -> None:
    leads = make_leads(FakeDatabase(), FakeHunter(), per_day=1)
    await leads.lookup("formlabs.com", start=0)
    assert (await leads.lookup("formlabs.com", start=0)).cached  # cache hits stay free
    with pytest.raises(LeadsCapReachedError):
        await leads.lookup("gymshark.com", start=0)


@pytest.mark.anyio
async def test_parallel_lookups_on_one_new_domain_make_one_call() -> None:
    fake = FakeHunter()
    leads = make_leads(FakeDatabase(), fake)
    results = await asyncio.gather(*(leads.lookup("formlabs.com", start=0) for _ in range(3)))
    assert len(fake.requests) == 1
    assert sum(not r.cached for r in results) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("status", [400, 401, 429])
async def test_auth_credit_and_param_errors_make_leads_unavailable(status: int) -> None:
    fake = FakeHunter(httpx2.Response(status, json={"errors": [{"id": "x"}]}))
    with pytest.raises(LeadsUnavailableError):
        await make_leads(FakeDatabase(), fake).lookup("formlabs.com", start=0)
    assert len(fake.requests) == 1  # no retry


@pytest.mark.anyio
@pytest.mark.parametrize("status", [403, 500, 503])
async def test_rate_limit_or_outage_retries_once(status: int) -> None:
    fake = FakeHunter(httpx2.Response(status), found(person()))
    lookup = await make_leads(FakeDatabase(), fake).lookup("formlabs.com", start=0)
    assert len(fake.requests) == 2 and lookup.contacts

    down = FakeHunter(httpx2.ConnectError("down"))
    with pytest.raises(LeadsUnavailableError):
        await make_leads(FakeDatabase(), down).lookup("formlabs.com", start=0)
    assert len(down.requests) == 2


@pytest.mark.anyio
async def test_a_withheld_domain_is_cached_as_done_so_it_spends_no_more_lookups() -> None:
    db = FakeDatabase()
    fake = FakeHunter(httpx2.Response(451), found(person("Sam", "Lee")))
    leads = make_leads(db, fake)
    assert (await leads.lookup("formlabs.com", start=0)).contacts == []
    again = await leads.lookup("formlabs.com", start=0)
    assert again.cached and again.contacts == []
    assert len(fake.requests) == 1 and len(db.lead_lookups) == 1
