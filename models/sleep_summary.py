from sqlalchemy import Column, String, Date, Numeric, Integer, DateTime, JSON, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from core.db import Base
import uuid

class SleepSummary(Base):
    __tablename__ = "sleep_summaries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    vital_record_id = Column(UUID(as_uuid=True), nullable=False)
    user_id = Column(UUID(as_uuid=True), nullable=False)
    calendar_date = Column(Date, nullable=False)
    provider = Column(String, nullable=False)
    state = Column(String, nullable=False, server_default="confirmed")  # 'tentative' | 'confirmed' | null

    duration = Column(Integer, nullable=True)
    total = Column(Integer, nullable=True)
    efficiency = Column(Numeric, nullable=True)
    score = Column(Integer, nullable=True)

    source_updated_at = Column(DateTime(timezone=True), nullable=False)
    raw_payload = Column(JSONB, nullable=False)
    ingested_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("user_id", "calendar_date", "provider", name="uq_user_date_provider"),
    )