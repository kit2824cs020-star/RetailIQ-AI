# Testing

## Automated tests (no database needed)
```bash
cd backend    && python -m unittest discover -s tests -v      # 54 tests: auth, tenancy, products, billing, purchases, inventory, shelves, analytics, forecast, BUY TODAY, festivals, assistant, OCR, seed
cd ai-service && python -m unittest discover -s tests -v      # split/leakage, metrics, baseline, evaluate→forecast pipeline
```
The backend tests run the real service layer against an in-memory MongoDB test double (`backend/tests/fakemongo.py`).
They cover: stock deduction/rollback, insufficient-stock blocking, unit conversion, totals/tax/discount, void, PO → receive once,
moving-average cost, ledger == stock invariant for all 13 business categories (seed), tenant isolation, BUY TODAY cases
(sufficient stock, low stock, open PO, near-expiry, out-of-stock, no history), observed-vs-assumed festival uplift, assistant answers
versus database values, OCR parsing/matching and a real Tesseract scan.

## Manual end-to-end checklist (run once after deployment)
1. Register (pick a category) → hero shows shop name + category banner. 2. Add supplier, shelf, product (see category fields).
3. Purchases → New purchase → stock rises. 4. POS → bill with kg + g → receipt prints → stock drops; try exceeding stock (blocked).
5. Sales history → void a bill → stock restored. 6. Scan a photo in POS / Purchases → verify rows → confirm. 7. Inventory → adjust, ledger.
8. `python seed.py --reset` for history → Analytics, Forecasts (Generate + Model comparison), Buy Today, Festivals, Assistant questions.
9. Register a second shop → confirm it sees none of the first shop's data.

## What has / has not been verified (honest status)
Verified by running code in the build sandbox: all backend business logic (54 tests), the AI-service data/split/metric/baseline/pipeline
logic (6 tests), Tesseract scanning, JSX syntax of all 29 frontend files, SVG validity.
**Not run in the sandbox (no network/packages):** the FastAPI HTTP layer and pydantic schemas, real MongoDB, `npm install`/`next build`,
the browser UI, Docker builds, Gemini calls, and the PyTorch TFT/LSTM and XGBoost models. They are implemented but untested —
run the checklist above and the two test commands in your environment before going live, and expect to fix small integration issues.
