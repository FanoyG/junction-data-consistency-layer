import os
from dotenv import load_dotenv

# Force loading values directly from your local .env file
load_dotenv()

class Settings:
    JUNCTION_TEAM_ID: str = os.getenv("JUNCTION_TEAM_ID", "")
    JUNCTION_API_KEY: str = os.getenv("JUNCTION_API_KEY", "")
    JUNCTION_WEBHOOK_SECRET: str = os.getenv("JUNCTION_WEBHOOK_SECRET", "")


settings = Settings()
