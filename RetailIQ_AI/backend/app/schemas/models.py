"""Request bodies (also drive the OpenAPI docs at /docs). Business rules are enforced in services."""
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict


class _B(BaseModel):
    model_config = ConfigDict(extra="ignore")

    def data(self) -> dict:
        return self.model_dump(exclude_unset=True)


class RegisterIn(_B):
    business_name: str
    owner_name: str
    email: str
    phone: Optional[str] = ""
    password: str
    category: str
    address: Optional[str] = ""


class LoginIn(_B):
    email: str
    password: str


class StaffIn(_B):
    name: str
    email: str
    password: str
    phone: Optional[str] = ""


class BusinessUpdate(_B):
    name: Optional[str] = None
    owner_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    settings: Optional[dict] = None


class ProductIn(_B):
    name: Optional[str] = None
    sku: Optional[str] = None
    barcode: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    selling_price: Optional[float] = None
    cost_price: Optional[float] = None
    stock: Optional[float] = None
    min_stock: Optional[float] = None
    max_stock: Optional[float] = None
    supplier_id: Optional[str] = None
    shelf_id: Optional[str] = None
    shelf_position: Optional[str] = None
    expiry_date: Optional[str] = None
    lead_time_days: Optional[int] = None
    tax_rate: Optional[float] = None
    image_url: Optional[str] = None
    notes: Optional[str] = None
    attributes: Optional[dict] = None
    active: Optional[bool] = None


class SupplierIn(_B):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    gstin: Optional[str] = None
    lead_time_days: Optional[int] = None
    notes: Optional[str] = None


class ShelfIn(_B):
    name: Optional[str] = None
    location: Optional[str] = None
    notes: Optional[str] = None
    capacity: Optional[float] = None


class ShelfAssign(_B):
    product_id: str
    shelf_id: Optional[str] = None
    position: Optional[str] = ""


class BillItem(_B):
    product_id: str
    quantity: float
    unit: Optional[str] = None
    unit_price: Optional[float] = None


class BillIn(_B):
    items: list[BillItem]
    discount: Optional[float] = 0
    discount_type: Optional[str] = "amount"
    tax_rate: Optional[float] = None
    payment_method: Optional[str] = "cash"
    customer_name: Optional[str] = ""
    customer_phone: Optional[str] = ""
    notes: Optional[str] = ""
    scan_id: Optional[str] = None


class VoidIn(_B):
    reason: Optional[str] = ""


class PurchaseItem(_B):
    product_id: str
    quantity: float
    unit: Optional[str] = None
    unit_cost: float
    batch_no: Optional[str] = None
    expiry_date: Optional[str] = None


class PurchaseIn(_B):
    items: list[PurchaseItem]
    supplier_id: Optional[str] = None
    supplier_name: Optional[str] = None
    invoice_no: Optional[str] = None
    date: Optional[str] = None
    expected_date: Optional[str] = None
    status: Optional[str] = "received"
    tax: Optional[float] = 0
    other_charges: Optional[float] = 0
    notes: Optional[str] = ""
    scan_id: Optional[str] = None
    source: Optional[str] = "manual"


class AdjustIn(_B):
    product_id: str
    new_stock: Optional[float] = None
    delta: Optional[float] = None
    reason: Optional[str] = "correction"
    note: Optional[str] = ""


class FestivalIn(_B):
    name: str
    date: str
    keywords: Any
    uplift_pct: Optional[float] = 30
    before: Optional[int] = 3
    after: Optional[int] = 1
    notes: Optional[str] = ""


class ChatIn(_B):
    message: str
    history: Optional[list[dict]] = None


class ForecastRunIn(_B):
    use_ai: Optional[bool] = True
    model: Optional[str] = "auto"


class EvaluateIn(_B):
    epochs: Optional[int] = None
