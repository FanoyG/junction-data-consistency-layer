# test_sleep_repository.py
import pytest
from datetime import datetime, timedelta
from sqlalchemy import select
from repository.sleep_repository import upsert_sleep_summary
from models.sleep_summary import SleepSummary

def make_sleep_payload(user_id, calendar_date_str, provider, updated_at, score=80, state="confirmed"):
    # Convert string date to datetime.date object for your SQLAlchemy model mapping
    parsed_date = datetime.strptime(calendar_date_str, "%Y-%m-%d").date()
    
    return {
        # Align keys perfectly with what repository/sleep_repository.py reads
        "vital_record_id": "e2e0eb04-6641-4858-9de5-649efb41b346",
        "user_id": user_id,
        "calendar_date": parsed_date,
        "source": {"provider": provider},
        "state": state,
        "duration": 28800,
        "total": 25000,
        "efficiency": 90.0, # Scaled percentage matching the DB expectations
        "score": score,
        "source_updated_at": updated_at,
        "updated_at": updated_at  # Keep as fallback key if needed
    }

@pytest.mark.asyncio
async def test_duplicate_event_is_ignored(db_session):
    """Same event sent twice should not create two rows or change data."""
    user_id = "1449752e-0d8a-40e0-9206-91ab099b2537"
    payload = make_sleep_payload(user_id, "2026-08-18", "oura", datetime(2026, 8, 18, 10, 0))

    await upsert_sleep_summary(db_session, payload)
    await upsert_sleep_summary(db_session, payload)  # exact duplicate

    result = await db_session.execute(select(SleepSummary).where(SleepSummary.user_id == user_id))
    rows = result.scalars().all()
    assert len(rows) == 1
    assert rows[0].score == 80

@pytest.mark.asyncio
async def test_late_older_data_is_rejected(db_session):
    """An older update arriving after a newer one should NOT overwrite it."""
    user_id = "1449752e-0d8a-40e0-9206-91ab099b2537"
    newer = make_sleep_payload(user_id, "2026-08-18", "oura", datetime(2026, 8, 18, 12, 0), score=90)
    older_arriving_late = make_sleep_payload(user_id, "2026-08-18", "oura", datetime(2026, 8, 18, 9, 0), score=50)

    await upsert_sleep_summary(db_session, newer)
    await upsert_sleep_summary(db_session, older_arriving_late)  # arrives after, but is older data

    result = await db_session.execute(select(SleepSummary).where(SleepSummary.user_id == user_id))
    row = result.scalar_one()
    assert row.score == 90  # newer data must survive

@pytest.mark.asyncio
async def test_genuinely_newer_data_replaces_old(db_session):
    """A real update (e.g. Garmin tentative -> confirmed) should replace the old row."""
    user_id = "1449752e-0d8a-40e0-9206-91ab099b2537"
    tentative = make_sleep_payload(user_id, "2026-08-18", "garmin", datetime(2026, 8, 18, 8, 0), score=70)
    confirmed = make_sleep_payload(user_id, "2026-08-18", "garmin", datetime(2026, 8, 18, 14, 0), score=88)

    await upsert_sleep_summary(db_session, tentative)
    await upsert_sleep_summary(db_session, confirmed)

    result = await db_session.execute(select(SleepSummary).where(SleepSummary.user_id == user_id))
    row = result.scalar_one()
    assert row.score == 88
    assert row.state == "confirmed"

@pytest.mark.asyncio
async def test_confirmed_always_upgrades_even_with_older_timestamp(db_session):
    """A confirmed summary must replace an existing tentative row even if its
    timestamp is OLDER than the tentative one — state upgrade always wins,
    timestamp ordering only matters when both rows are the same state."""
    user_id = "1449752e-0d8a-40e0-9206-91ab099b2537"
    tentative = make_sleep_payload(
        user_id, "2026-08-18", "garmin", datetime(2026, 8, 18, 14, 0),
        score=70, state="tentative"
    )
    confirmed_but_older = make_sleep_payload(
        user_id, "2026-08-18", "garmin", datetime(2026, 8, 18, 8, 0),
        score=88, state="confirmed"
    )

    await upsert_sleep_summary(db_session, tentative)
    await upsert_sleep_summary(db_session, confirmed_but_older)

    result = await db_session.execute(select(SleepSummary).where(SleepSummary.user_id == user_id))
    row = result.scalar_one()
    assert row.state == "confirmed"
    assert row.score == 88  # confirmed data wins despite older timestamp