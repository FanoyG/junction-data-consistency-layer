from datetime import datetime
from repository.sleep_repository import upsert_sleep_summary
from schemas.sleep_summary import SleepSummaryData

class SleepIngestionService:
    async def ingest_sleep_event(self, session, payload: SleepSummaryData):
        sleep_data = payload.model_dump(mode="python")

        # Junction's real payload doesn't reliably include a usable "updated_at".
        # We try updated_at -> created_at -> bedtime_stop -> fall back to our own
        # server receipt time. This becomes our ordering signal, since we don't
        # trust their deprecated created_at field for ordering.
        raw_ts = (
            getattr(payload, "updated_at", None)
            or getattr(payload, "created_at", None)
            or getattr(payload, "bedtime_stop", None)
            or datetime.now()
        )

        if isinstance(raw_ts, str):
            raw_ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))

        sleep_data["source_updated_at"] = raw_ts
        sleep_data["source"] = {"provider": payload.source.provider}
        sleep_data["vital_record_id"] = payload.id
        sleep_data["state"] = sleep_data.get("state") or "confirmed"

        if payload.efficiency is not None:
            sleep_data["efficiency"] = float(payload.efficiency) * 100.0

        await upsert_sleep_summary(session, sleep_data)