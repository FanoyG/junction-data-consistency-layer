import json
from datetime import date, datetime
from sqlalchemy.dialects.postgresql import insert
from models.sleep_summary import SleepSummary
from uuid import UUID

# Quick custom helper to handle dates in tests
def json_serial(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()

    if isinstance(obj, UUID):
        return str(obj)
    raise TypeError(f"Type {type(obj)} not serializable")

async def upsert_sleep_summary(session, sleep_data: dict):

    safe_raw_payload = json.loads(json.dumps(sleep_data, default=json_serial))

    stmt = insert(SleepSummary).values(
        vital_record_id=sleep_data["vital_record_id"],
        user_id=sleep_data["user_id"],
        calendar_date=sleep_data["calendar_date"],
        provider=sleep_data["source"]["provider"],
        state=sleep_data["state"],
        duration=sleep_data.get("duration"),
        total=sleep_data.get("total"),
        efficiency=sleep_data.get("efficiency"),
        score=sleep_data.get("score"),
        source_updated_at=sleep_data["source_updated_at"],
        raw_payload=safe_raw_payload,
    )

    upsert_stmt = stmt.on_conflict_do_update(
        constraint="uq_user_date_provider",
        set_={
            "vital_record_id": stmt.excluded.vital_record_id,
            "state": stmt.excluded.state,
            "duration": stmt.excluded.duration,
            "total": stmt.excluded.total,
            "efficiency": stmt.excluded.efficiency,
            "score": stmt.excluded.score,
            "source_updated_at": stmt.excluded.source_updated_at,
            "raw_payload": stmt.excluded.raw_payload,
        },
        # Rule 1: tentative -> confirmed is always a real upgrade, regardless of timestamp.
        # Rule 2: same state (e.g. confirmed -> confirmed) only overwrites if genuinely newer.
        where=(
            (SleepSummary.state == "tentative") & (stmt.excluded.state == "confirmed")
        ) | (
            (SleepSummary.state == stmt.excluded.state)
            & (SleepSummary.source_updated_at < stmt.excluded.source_updated_at)
        ),
    )

    await session.execute(upsert_stmt)
    await session.commit()