from fastapi import FastAPI
from routes.sleep_routes import router as sleep_router

app = FastAPI(title="Junction Data Consistency Layer")

app.include_router(sleep_router)

@app.get("/health")
async def health_check():
    return {"status": "ok"}