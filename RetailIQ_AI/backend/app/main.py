import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app import config
from app.database import ensure_indexes, get_db, ping
from app.routes import core, ops
from app.services.utils import ServiceError

log = logging.getLogger("smart-grocery")
app = FastAPI(title="Smart Grocery AI — Business Platform API", version="2.0.0",
              description="Multi-tenant retail management API: auth, products, POS, purchases, inventory, shelves, analytics, forecasting, festivals, scanning and an AI assistant.")

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                   allow_origin_regex=config.CORS_ORIGIN_REGEX or None,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(ServiceError)
async def service_error(_: Request, e: ServiceError):
    return JSONResponse(status_code=e.status, content={"error": {"message": e.message, "code": e.code, "details": e.details}})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, e: RequestValidationError):
    msgs = []
    for err in e.errors():
        loc = ".".join(str(x) for x in err["loc"] if x not in ("body", "query"))
        msgs.append(f"{loc}: {err['msg']}" if loc else err["msg"])
    return JSONResponse(status_code=422, content={"error": {"message": "; ".join(msgs) or "Invalid request.", "code": "validation_error"}})


@app.exception_handler(Exception)
async def unhandled(_: Request, e: Exception):
    log.exception("Unhandled error")
    return JSONResponse(status_code=500, content={"error": {"message": "Something went wrong on the server. Please try again.", "code": "server_error"}})


@app.on_event("startup")
def startup():
    try:
        ensure_indexes(get_db())
    except Exception as e:  # app still boots; /api/health/ready reports the DB state
        log.warning("Could not ensure indexes at startup: %s", e)


app.include_router(core.router, prefix="/api")
app.include_router(ops.router, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "smart-grocery-backend", "version": app.version}


@app.get("/api/health/ready", tags=["Health"])
def ready():
    ok = ping()
    return JSONResponse(status_code=200 if ok else 503, content={"status": "ready" if ok else "database_unavailable",
                                                                   "gemini_configured": bool(config.GEMINI_API_KEY),
                                                                   "ai_service_configured": bool(config.AI_SERVICE_URL)})
