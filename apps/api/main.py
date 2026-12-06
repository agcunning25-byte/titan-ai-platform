
from fastapi import FastAPI

app = FastAPI(
    title="TITAN API",
    description="Autonomous Retail Intelligence & Decision Platform",
    version="0.1.0",
)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "TITAN",
        "version": "0.1.0",
    }
