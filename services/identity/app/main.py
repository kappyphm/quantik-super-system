from fastapi import FastAPI
from pydantic import BaseModel

from app.config import Settings

settings = Settings()
app = FastAPI(title="Quantik Identity")


class Plan(BaseModel):
    code: str
    price_vnd: int
    duration_days: int
    analysis_quota: int
    screening_quota: int


class QuotaCheck(BaseModel):
    account_id: str
    kind: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "identity"}


@app.get("/api/v1/plans")
def list_plans():
    return {"plans": []}


@app.post("/internal/quota/check")
def quota_check(body: QuotaCheck):
    return {"allowed": True, "account_id": body.account_id, "kind": body.kind}


@app.post("/api/v1/orders")
def create_order():
    return {"status": "not_implemented"}
