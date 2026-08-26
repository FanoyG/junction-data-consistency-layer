# scripts/create_tables.py
import asyncio
from core.db import engine, Base
from models.sleep_summary import SleepSummary  # import so Base knows about this model

async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created successfully.")

if __name__ == "__main__":
    asyncio.run(create_tables())