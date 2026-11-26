from fastapi import APIRouter, Depends, File, Form, UploadFile
from app.deps import Ctx, get_ctx, require_owner
from app.schemas.models import *
from app.services import (billing_service as bs, purchase_service as pu, analytics_service as an, forecast_service as fs,
                          recommendation_service as rec, festival_service as fest, assistant_service as asst, ocr_service as ocr)
from app.services.utils import clean

router = APIRouter()


# ---------- billing ----------
@router.post("/billing", tags=["Billing"], status_code=201)
def create_bill(body: BillIn, ctx: Ctx = Depends(get_ctx)):
    d = body.data()
    return bs.create_bill(ctx.db, ctx.business, ctx.user, d, source="scan" if d.get("scan_id") else "pos")


@router.get("/billing", tags=["Billing"])
def list_bills(date_from: str | None = None, date_to: str | None = None, search: str = "", status: str | None = None,
               page: int = 1, page_size: int = 20, ctx: Ctx = Depends(get_ctx)):
    return bs.list_bills(ctx.db, ctx.business, date_from, date_to, search, status, page, page_size)


@router.get("/billing/{sale_id}", tags=["Billing"])
def get_bill(sale_id: str, ctx: Ctx = Depends(get_ctx)):
    return bs.get_bill(ctx.db, ctx.business, sale_id)


@router.post("/billing/{sale_id}/void", tags=["Billing"])
def void_bill(sale_id: str, body: VoidIn, ctx: Ctx = Depends(require_owner)):
    return bs.void_bill(ctx.db, ctx.business, ctx.user, sale_id, body.reason or "")


# ---------- purchases ----------
@router.post("/purchases", tags=["Purchases"], status_code=201)
def create_purchase(body: PurchaseIn, ctx: Ctx = Depends(get_ctx)):
    d = body.data()
    if d.get("scan_id"):
        d["source"] = "scan"
    return pu.create(ctx.db, ctx.business, ctx.user, d)


@router.get("/purchases", tags=["Purchases"])
def list_purchases(status: str | None = None, supplier_id: str | None = None, date_from: str | None = None,
                   date_to: str | None = None, page: int = 1, page_size: int = 20, ctx: Ctx = Depends(get_ctx)):
    return pu.list_purchases(ctx.db, ctx.business, status, supplier_id, date_from, date_to, page, page_size)


@router.get("/purchases/{pid}", tags=["Purchases"])
def get_purchase(pid: str, ctx: Ctx = Depends(get_ctx)):
    return pu.get(ctx.db, ctx.business, pid)


@router.post("/purchases/{pid}/receive", tags=["Purchases"])
def receive_purchase(pid: str, ctx: Ctx = Depends(get_ctx)):
    return pu.receive(ctx.db, ctx.business, ctx.user, pid)


@router.post("/purchases/{pid}/cancel", tags=["Purchases"])
def cancel_purchase(pid: str, ctx: Ctx = Depends(get_ctx)):
    return pu.cancel(ctx.db, ctx.business, ctx.user, pid)


# ---------- scanning (never changes stock; confirmation does) ----------
@router.post("/scan/sales", tags=["Scan"])
def scan_sales(file: UploadFile = File(...), ctx: Ctx = Depends(get_ctx)):
    return ocr.scan(ctx.db, ctx.business, ctx.user, file.file.read(), file.filename or "upload", file.content_type or "", "sale")


@router.post("/scan/purchases", tags=["Scan"])
def scan_purchases(file: UploadFile = File(...), ctx: Ctx = Depends(get_ctx)):
    return ocr.scan(ctx.db, ctx.business, ctx.user, file.file.read(), file.filename or "upload", file.content_type or "", "purchase")


# ---------- analytics ----------
@router.get("/analytics/overview", tags=["Analytics"])
def analytics_overview(date_from: str | None = None, date_to: str | None = None, granularity: str | None = None,
                       ctx: Ctx = Depends(get_ctx)):
    return an.overview(ctx.db, ctx.business, date_from, date_to, granularity)


@router.get("/analytics/dashboard", tags=["Analytics"])
def dashboard(ctx: Ctx = Depends(get_ctx)):
    return an.dashboard(ctx.db, ctx.business)


# ---------- forecasts / recommendations ----------
@router.get("/forecasts", tags=["Forecasts"])
def forecast_latest(product_id: str | None = None, ctx: Ctx = Depends(get_ctx)):
    doc = fs.latest(ctx.db, ctx.business["_id"])
    return {"forecast": fs.public(doc, product_id, db=ctx.db, business_id=ctx.business["_id"]),
            "evaluation": fs.latest_evaluation(ctx.db, ctx.business["_id"])}


@router.post("/forecasts/run", tags=["Forecasts"])
def forecast_run(body: ForecastRunIn, ctx: Ctx = Depends(get_ctx)):
    doc = fs.run(ctx.db, ctx.business, ctx.user, use_ai=bool(body.use_ai), model=body.model or "auto")
    return fs.public(doc)


@router.post("/forecasts/evaluate", tags=["Forecasts"])
def forecast_evaluate(body: EvaluateIn, ctx: Ctx = Depends(get_ctx)):
    return fs.run_evaluation(ctx.db, ctx.business, ctx.user, body.epochs)


@router.get("/recommendations", tags=["Forecasts"])
def recommendations(ctx: Ctx = Depends(get_ctx)):
    return rec.compute(ctx.db, ctx.business, ctx.user)


# ---------- festivals ----------
@router.get("/festivals", tags=["Festivals"])
def festivals(horizon_days: int = 120, ctx: Ctx = Depends(get_ctx)):
    return fest.upcoming(ctx.db, ctx.business, horizon_days=min(max(horizon_days, 7), 400))


@router.post("/festivals/custom", tags=["Festivals"], status_code=201)
def festival_add(body: FestivalIn, ctx: Ctx = Depends(get_ctx)):
    return fest.custom_add(ctx.db, ctx.business, ctx.user, body.data())


@router.delete("/festivals/custom/{fid}", tags=["Festivals"])
def festival_delete(fid: str, ctx: Ctx = Depends(get_ctx)):
    return fest.custom_delete(ctx.db, ctx.business, ctx.user, fid)


# ---------- assistant ----------
@router.post("/assistant/chat", tags=["Assistant"])
def assistant_chat(body: ChatIn, ctx: Ctx = Depends(get_ctx)):
    return asst.chat(ctx.db, ctx.business, ctx.user, body.message, body.history)
