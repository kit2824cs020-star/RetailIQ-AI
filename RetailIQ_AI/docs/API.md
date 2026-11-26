# API reference
Base URL `…/api`. Interactive docs: `/docs` (Swagger) and `/redoc`. Auth: `Authorization: Bearer <token>`.
Errors: `{"error": {"message": "...", "code": "...", "details": ...}}` with 4xx/5xx status.

| Area | Method & path | Notes |
|---|---|---|
| Health | `GET /health`, `GET /health/ready` | ready checks MongoDB |
| Auth | `GET /business/categories` | public, signup cards |
| | `POST /auth/register` | `business_name, owner_name, email, phone, password, category, address` → token + business config |
| | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` | logout revokes all of the user's tokens |
| | `GET/POST /auth/users`, `/auth/staff` · `PATCH /business` · `GET /audit` | owner only |
| Products | `GET /products` (`search,category,supplier_id,shelf_id,status,sort,order,page,page_size`) · `POST` · `GET/PUT/DELETE /products/{id}` · `GET /products/meta` | delete = owner; archives if history exists |
| Suppliers | `GET/POST /suppliers` · `PUT/DELETE /suppliers/{id}` | |
| Shelves | `GET/POST /shelves` · `PUT/DELETE /shelves/{id}` · `POST /shelves/assign` | |
| Billing | `POST /billing` · `GET /billing` · `GET /billing/{id}` (receipt data) · `POST /billing/{id}/void` | body: `items[{product_id,quantity,unit,unit_price?}], discount, discount_type, tax_rate, payment_method, customer_name, scan_id?` |
| Purchases | `POST /purchases` (`status: received|ordered`) · `GET /purchases` · `GET /purchases/{id}` · `POST /purchases/{id}/receive|cancel` | |
| Scan | `POST /scan/sales`, `POST /scan/purchases` (multipart `file`) | returns matched lines for verification; never changes stock |
| Inventory | `GET /inventory/summary` · `GET /inventory/movements` · `POST /inventory/adjust` | |
| Analytics | `GET /analytics/overview?date_from&date_to&granularity` · `GET /analytics/dashboard` | |
| Forecasts | `GET /forecasts?product_id` · `POST /forecasts/run` · `POST /forecasts/evaluate` · `GET /recommendations` | BUY TODAY + stock-out risks |
| Festivals | `GET /festivals?horizon_days` · `POST /festivals/custom` · `DELETE /festivals/custom/{id}` | |
| Assistant | `POST /assistant/chat` `{message, history[]}` | |

AI service (internal): `GET /health`, `POST /evaluate`, `POST /forecast`.
