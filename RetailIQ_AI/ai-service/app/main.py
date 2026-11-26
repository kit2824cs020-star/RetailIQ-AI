import logging
from typing import Any, Optional
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from app import pipeline
from app.baseline import Baseline
from app.nn_models import _OK as TORCH_OK, _WHY as TORCH_WHY
from app.xgb_model import _OK as XGB_OK, _WHY as XGB_WHY

log = logging.getLogger("ai-service")
app = FastAPI(title="Smart Grocery AI — Forecasting Service", version="2.0.0")


class Payload(BaseModel):
    model_config = ConfigDict(extra="allow")
    business_id: Optional[str] = "default"
    start: str
    end: str
    horizon: int = 30
    products: list[dict]
    festival_strength: list[Any] = []
    model: Optional[str] = "auto"
    epochs: Optional[int] = None


@app.get("/health")
def health():
    return {"status": "ok", "torch": TORCH_OK, "xgboost": XGB_OK, "notes": [x for x in (TORCH_WHY, XGB_WHY) if x]}


@app.post("/evaluate")
def evaluate(p: Payload):
    try:
        return pipeline.evaluate(p.model_dump())
    except Exception as e:
        log.exception("evaluate failed")
        return JSONResponse(status_code=500, content={"status": "error", "message": f"{type(e).__name__}: {e}"})


@app.post("/forecast")
def forecast(p: Payload):
    try:
        return pipeline.forecast(p.model_dump())
    except Exception as e:
        log.exception("forecast failed")
        return JSONResponse(status_code=500, content={"status": "error", "message": f"{type(e).__name__}: {e}"})
