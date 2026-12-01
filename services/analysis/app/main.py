from fastapi import FastAPI
from pydantic import BaseModel

from app.config import Settings
from app.cache import AnalysisCache

settings = Settings()
app = FastAPI(title="Quantik Analysis")
cache = AnalysisCache(settings.redis_url)


class AnalysisRequest(BaseModel):
    symbol: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "analysis"}


@app.post("/api/v1/analyses", status_code=202)
def create_analysis(body: AnalysisRequest):
    cached = cache.get(body.symbol)
    if cached is not None:
        return {"symbol": body.symbol, "status": "cached"}
    if not cache.acquire_lock(body.symbol):
        return {"symbol": body.symbol, "status": "queued"}
    return {"symbol": body.symbol, "status": "accepted"}


@app.get("/api/v1/analyses/{job_id}")
def get_analysis(job_id: str):
    return {"job_id": job_id, "status": "unknown"}
