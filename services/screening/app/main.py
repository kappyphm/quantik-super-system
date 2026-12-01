from fastapi import FastAPI

from app.config import Settings

settings = Settings()
app = FastAPI(title="Quantik Screening")


@app.get("/health")
def health():
    return {"status": "ok", "service": "screening"}


@app.get("/api/v1/screenings/latest")
def latest(slot: str = "ALL"):
    return {"slot": slot, "run": None}


@app.get("/api/v1/screenings/{run_id}/board")
def board(run_id: str):
    return {"run_id": run_id, "rows": []}
