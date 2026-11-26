from fastapi import APIRouter, Depends, Query
from app import categories as cats
from app.database import get_db
from app.deps import Ctx, get_ctx, require_owner
from app.schemas.models import *
from app.services import auth_service, product_service as ps, inventory_service as inv, audit
from app.services.utils import clean

router = APIRouter()


# ---------- auth / business ----------
@router.get("/business/categories", tags=["Auth"])
def categories_catalog():
    """Public: category cards for the signup screen."""
    return cats.public_catalog()


@router.post("/auth/register", tags=["Auth"], status_code=201)
def register(body: RegisterIn, ctx_db=Depends(get_db)):
    return auth_service.register(ctx_db, body.data())


@router.post("/auth/login", tags=["Auth"])
def login(body: LoginIn, ctx_db=Depends(get_db)):
    return auth_service.login(ctx_db, body.email, body.password)


@router.get("/auth/me", tags=["Auth"])
def me(ctx: Ctx = Depends(get_ctx)):
    return {"user": auth_service.public_user(ctx.user), "business": auth_service.public_business(ctx.business)}


@router.post("/auth/logout", tags=["Auth"])
def logout(ctx: Ctx = Depends(get_ctx)):
    auth_service.logout(ctx.db, ctx.user)
    return {"ok": True}


@router.get("/auth/users", tags=["Auth"])
def users(ctx: Ctx = Depends(require_owner)):
    return auth_service.list_users(ctx.db, ctx.business["_id"])


@router.post("/auth/staff", tags=["Auth"], status_code=201)
def staff(body: StaffIn, ctx: Ctx = Depends(require_owner)):
    return auth_service.create_staff(ctx.db, ctx.user, ctx.business, body.data())


@router.patch("/business", tags=["Auth"])
def update_business(body: BusinessUpdate, ctx: Ctx = Depends(require_owner)):
    return auth_service.update_business(ctx.db, ctx.user, ctx.business, body.data())


@router.get("/audit", tags=["Auth"])
def audit_log(limit: int = Query(100, le=500), ctx: Ctx = Depends(require_owner)):
    rows = list(ctx.db["audit_logs"].find({"business_id": ctx.business["_id"]}).sort("created_at", -1).limit(limit))
    return clean(rows)


# ---------- products ----------
@router.get("/products/meta", tags=["Products"])
def product_meta(ctx: Ctx = Depends(get_ctx)):
    cfg = cats.public_config(ctx.business["category"])
    return {"config": cfg, "categories": ps.categories_in_use(ctx.db, ctx.business["_id"]),
            "suppliers": [{"id": s["_id"], "name": s["name"], "lead_time_days": s.get("lead_time_days", 2)}
                          for s in ctx.db["suppliers"].find({"business_id": ctx.business["_id"]}).sort("name", 1)],
            "shelves": [{"id": s["_id"], "name": s["name"]} for s in ctx.db["shelves"].find({"business_id": ctx.business["_id"]}).sort("name", 1)]}


@router.get("/products", tags=["Products"])
def list_products(search: str = "", category: str | None = None, supplier_id: str | None = None, shelf_id: str | None = None,
                  status: str | None = None, sort: str = "name", order: str = "asc", page: int = 1,
                  page_size: int = 20, include_inactive: bool = False, ctx: Ctx = Depends(get_ctx)):
    return ps.list_products(ctx.db, ctx.business, search, category, supplier_id, shelf_id, status, sort, order, page,
                            page_size, include_inactive)


@router.post("/products", tags=["Products"], status_code=201)
def create_product(body: ProductIn, ctx: Ctx = Depends(get_ctx)):
    return ps.create(ctx.db, ctx.business, ctx.user, body.data())


@router.get("/products/{pid}", tags=["Products"])
def get_product(pid: str, ctx: Ctx = Depends(get_ctx)):
    return ps.get(ctx.db, ctx.business, pid)


@router.put("/products/{pid}", tags=["Products"])
def update_product(pid: str, body: ProductIn, ctx: Ctx = Depends(get_ctx)):
    return ps.update(ctx.db, ctx.business, ctx.user, pid, body.data())


@router.delete("/products/{pid}", tags=["Products"])
def delete_product(pid: str, ctx: Ctx = Depends(require_owner)):
    return ps.delete(ctx.db, ctx.business, ctx.user, pid)


# ---------- suppliers ----------
@router.get("/suppliers", tags=["Suppliers"])
def suppliers(ctx: Ctx = Depends(get_ctx)):
    return ps.supplier_list(ctx.db, ctx.business["_id"])


@router.post("/suppliers", tags=["Suppliers"], status_code=201)
def supplier_create(body: SupplierIn, ctx: Ctx = Depends(get_ctx)):
    return ps.supplier_create(ctx.db, ctx.business, ctx.user, body.data())


@router.put("/suppliers/{sid}", tags=["Suppliers"])
def supplier_update(sid: str, body: SupplierIn, ctx: Ctx = Depends(get_ctx)):
    return ps.supplier_update(ctx.db, ctx.business, ctx.user, sid, body.data())


@router.delete("/suppliers/{sid}", tags=["Suppliers"])
def supplier_delete(sid: str, ctx: Ctx = Depends(require_owner)):
    return ps.supplier_delete(ctx.db, ctx.business, ctx.user, sid)


# ---------- shelves ----------
@router.get("/shelves", tags=["Shelves"])
def shelves(ctx: Ctx = Depends(get_ctx)):
    return ps.shelf_overview(ctx.db, ctx.business)


@router.post("/shelves", tags=["Shelves"], status_code=201)
def shelf_create(body: ShelfIn, ctx: Ctx = Depends(get_ctx)):
    return ps.shelf_create(ctx.db, ctx.business, ctx.user, body.data())


@router.put("/shelves/{sid}", tags=["Shelves"])
def shelf_update(sid: str, body: ShelfIn, ctx: Ctx = Depends(get_ctx)):
    return ps.shelf_update(ctx.db, ctx.business, ctx.user, sid, body.data())


@router.delete("/shelves/{sid}", tags=["Shelves"])
def shelf_delete(sid: str, ctx: Ctx = Depends(get_ctx)):
    return ps.shelf_delete(ctx.db, ctx.business, ctx.user, sid)


@router.post("/shelves/assign", tags=["Shelves"])
def shelf_assign(body: ShelfAssign, ctx: Ctx = Depends(get_ctx)):
    return ps.shelf_assign(ctx.db, ctx.business, ctx.user, body.product_id, body.shelf_id, body.position or "")


# ---------- inventory ----------
@router.get("/inventory/summary", tags=["Inventory"])
def inventory_summary(ctx: Ctx = Depends(get_ctx)):
    return inv.summary(ctx.db, ctx.business)


@router.get("/inventory/movements", tags=["Inventory"])
def inventory_movements(product_id: str | None = None, type: str | None = None, date_from: str | None = None,
                        date_to: str | None = None, page: int = 1, page_size: int = 30, ctx: Ctx = Depends(get_ctx)):
    return inv.movements(ctx.db, ctx.business, product_id, type, date_from, date_to, page, page_size)


@router.post("/inventory/adjust", tags=["Inventory"])
def inventory_adjust(body: AdjustIn, ctx: Ctx = Depends(get_ctx)):
    return inv.adjust(ctx.db, ctx.business, ctx.user, body.product_id, body.new_stock, body.delta, body.reason or "correction", body.note or "")
