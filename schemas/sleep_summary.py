# schemas/sleep_summary.py
from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional
from uuid import UUID

class SourceSchema(BaseModel):
    provider: str
    type: Optional[str] = "unknown"
    device_id: Optional[str] = None
    app_id: Optional[str] = None

class SleepSummaryData(BaseModel):
    id: UUID
    user_id: UUID
    calendar_date: date
    source: SourceSchema
    state: Optional[str] = "completed"
    duration: Optional[int] = None
    total: Optional[int] = None
    efficiency: Optional[float] = None
    score: Optional[int] = Field(None, alias="score")
    
    # CRITICAL FIX: Junction uses created_at, NOT updated_at in the data block!
    created_at: datetime 
    
    # Additional fields provided by Junction
    bedtime_start: Optional[datetime] = None
    bedtime_stop: Optional[datetime] = None
    timezone_offset: Optional[int] = None

    class Config:
        extra = "allow"
        populate_by_name = True

class JunctionWebhookEnvelope(BaseModel):
    event_type: str
    team_id: UUID
    user_id: UUID
    client_user_id: Optional[str] = None
    data: SleepSummaryData
