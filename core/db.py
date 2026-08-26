# core/db.py
import os
import json
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy.orm import declarative_base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://postgres:password@localhost:5432/junction_db")

Base = declarative_base()

def custom_json_serializer(obj):
    return json.dumps(obj, default=str)  # converts datetime -> ISO string automatically

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    json_serializer=custom_json_serializer,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

async def get_db_session():
    async with AsyncSessionLocal() as session:
        yield session