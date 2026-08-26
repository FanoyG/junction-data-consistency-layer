from services.sleep_service import SleepIngestionService
from schemas.sleep_summary import SleepSummaryData

class SleepController:
    def __init__(self, service: SleepIngestionService):
        self.service = service

    async def handle_sleep_event(self, session, payload: SleepSummaryData):
        # Transaction boundary lives here, same as your Auth pattern
        await self.service.ingest_sleep_event(session, payload)
        return {"status": "processed", "user_id": str(payload.user_id), "calendar_date": str(payload.calendar_date)}