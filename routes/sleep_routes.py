from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from core.db import get_db_session
from schemas.sleep_summary import SleepSummaryData, JunctionWebhookEnvelope
from controllers.sleep_controller import SleepController
from services.sleep_service import SleepIngestionService
from core.security import verify_junction_signature

router = APIRouter(prefix="/webhooks/junction", tags=["junction-sleep"], dependencies=[Depends(verify_junction_signature)])

def get_sleep_controller() -> SleepController:
    return SleepController(service=SleepIngestionService())

@router.post("/sleep")
async def receive_sleep_event(
    payload: JunctionWebhookEnvelope,
    session: AsyncSession = Depends(get_db_session),
    controller: SleepController = Depends(get_sleep_controller),
):
    # Unwraps the Junction envelope and sends only the clean sleep data down to the controller
    return await controller.handle_sleep_event(session, payload.data)
