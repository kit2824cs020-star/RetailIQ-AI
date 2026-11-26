"""Document scanning for handwritten sales notes and supplier invoices.

Pipeline: file -> (Gemini Vision if configured | Tesseract OCR) -> structured lines -> fuzzy match to
products -> returned for HUMAN VERIFICATION. Nothing here changes stock; stock only changes when the
user confirms through /billing or /purchases (which then link the scan_id)."""
from __future__ import annotations
import io
import json
import re
from difflib import SequenceMatcher
from app import config
from app.services.utils import ServiceError, new_id, now_iso, norm_unit, clean, parse_date

IMG_TYPES = {"image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"}
UNIT_RX = r"(kgs?|kilos?|kilograms?|gms?|grams?|g|ltrs?|lt|litres?|liters?|l|ml|pcs?|pieces?|nos|pkts?|packets?|packs?|bottles?|btl|box(?:es)?|dozen|dz|pairs?|sets?|strips?|meters?|mtr)"
QTY_UNIT = re.compile(rf"(?<![\w.])(\d+(?:[.,]\d+)?)\s*{UNIT_RX}\b", re.I)
NUM = re.compile(r"(?<![\w])(\d+(?:[.,]\d+)?)(?![\w])")
SKIP = re.compile(r"\b(total|sub\s*total|grand|gst|cgst|sgst|igst|tax|invoice|bill\s*no|date|phone|ph|mob|gstin|thank|amount|balance|"
                  r"cash|upi|change|round|discount|qty|quantity|rate|item|s\.?no|particulars|description)\b", re.I)


def _f(x):
    return float(str(x).replace(",", "."))


def parse_text(text: str) -> dict:
    items, warnings = [], []
    invoice = None
    m = re.search(r"(?:invoice|inv|bill)\s*(?:no|number|#)?\s*[:.\-]?\s*([A-Za-z0-9][A-Za-z0-9\-/]{2,})", text, re.I)
    if m and re.search(r"\d", m.group(1)):
        invoice = m.group(1)
    d = None
    for rx, fmt in ((r"\b(\d{4})-(\d{2})-(\d{2})\b", "ymd"), (r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})\b", "dmy")):
        mm = re.search(rx, text)
        if mm:
            try:
                g = mm.groups()
                d = parse_date(f"{g[0]}-{g[1]}-{g[2]}") if fmt == "ymd" else parse_date(f"{g[2]}-{int(g[1]):02d}-{int(g[0]):02d}")
                break
            except ServiceError:
                pass
    for raw in text.splitlines():
        line = raw.strip(" \t|-_*.:;")
        if len(line) < 3 or not re.search(r"[^\W\d_]{2,}", line):
            continue
        if SKIP.search(line) and not QTY_UNIT.search(line):
            continue
        if not re.search(r"\d", line):   # item lines always carry a number; shop names/headers do not
            continue
        qty = unit = None
        work = line
        mult = 1.0
        mm = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*[xX×*]\s+", work)   # "2 x Sugar 1kg"
        if mm:
            mult = _f(mm.group(1)); work = work[mm.end():]
        mu = QTY_UNIT.search(work)
        if mu:
            qty, unit = _f(mu.group(1)) * mult, norm_unit(mu.group(2))
            work = work[:mu.start()] + " " + work[mu.end():]
        elif mult != 1.0:
            qty = mult
        # leading "2 x Sugar" / "2 Sugar"
        lead = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*(?:x|X|\*|no\.?|nos)?\s+(?=[^\W\d_])", work)
        if qty is None and lead:
            qty = _f(lead.group(1)); work = work[lead.end():]
        nums = [_f(x) for x in NUM.findall(work)]
        name = re.sub(r"\d+(?:[.,]\d+)?", " ", work)
        name = re.sub(r"[@xX×*=/\\|₹$]|\brs\.?\b|\binr\b", " ", name, flags=re.I)
        name = re.sub(r"\s+", " ", name).strip(" -:,.()")
        if len(name) < 2:
            continue
        price = None
        if nums:
            # "rate amount" pairs: first is rate; a single trailing number is taken as the rate
            if qty is None and len(nums) >= 2:
                qty, price = nums[0], nums[1]
            else:
                price = nums[0]
        if qty is None:
            qty = 1.0
            warnings.append(f"No quantity found for '{name}' — assumed 1. Please verify.")
        items.append({"raw_text": raw.strip(), "name": name, "quantity": qty, "unit": unit, "price": price})
    return {"items": items, "invoice_no": invoice, "date": d.isoformat() if d else None, "warnings": warnings}


# ---------------------------- providers -----------------------------------------------
def _pdf_text_or_images(data: bytes):
    try:
        import fitz  # PyMuPDF
    except Exception:
        raise ServiceError(501, "PDF support needs PyMuPDF (pip install pymupdf).")
    doc = fitz.open(stream=data, filetype="pdf")
    text = "\n".join(p.get_text() for p in doc).strip()
    images = []
    if len(text) < 30:  # scanned PDF -> rasterise first pages
        for i, page in enumerate(doc):
            if i >= 3:
                break
            images.append(page.get_pixmap(dpi=200).tobytes("png"))
    return text, images


def _tesseract(img_bytes: bytes) -> str:
    try:
        import pytesseract
        from PIL import Image, ImageOps
    except Exception:
        raise ServiceError(501, "Tesseract OCR is not installed on the server (apt install tesseract-ocr; pip install pytesseract pillow).")
    img = Image.open(io.BytesIO(img_bytes))
    img = ImageOps.exif_transpose(img).convert("L")
    if min(img.size) < 900:
        k = 900 / min(img.size)
        img = img.resize((int(img.width * k), int(img.height * k)))
    img = ImageOps.autocontrast(img)
    try:
        return pytesseract.image_to_string(img, config="--psm 6")
    except Exception as e:
        raise ServiceError(501, f"Tesseract failed: {e}")


PROMPT = """You read photos/scans of grocery & retail sales notes or supplier invoices (printed or handwritten, English or Tamil).
Return ONLY JSON: {"supplier": string|null, "invoice_no": string|null, "date": "YYYY-MM-DD"|null,
"items": [{"name": string, "quantity": number, "unit": "kg|g|l|ml|pcs|packet|bottle|box|dozen|pair|set|strip|meter"|null, "price": number|null}]}.
"price" is the per-unit rate if shown, otherwise null. Do not invent items; skip totals, taxes and headers. If unsure of a value use null."""


def _gemini(data: bytes, mime: str) -> dict:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    resp = client.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=[types.Part.from_bytes(data=data, mime_type=mime), PROMPT],
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0))
    txt = (resp.text or "").strip()
    txt = re.sub(r"^```(?:json)?|```$", "", txt).strip()
    j = json.loads(txt)
    items = []
    for it in j.get("items", []):
        try:
            items.append({"raw_text": it.get("name"), "name": str(it["name"]).strip(), "quantity": float(it.get("quantity") or 1),
                          "unit": norm_unit(it.get("unit")), "price": (float(it["price"]) if it.get("price") not in (None, "") else None)})
        except (KeyError, TypeError, ValueError):
            continue
    return {"items": items, "invoice_no": j.get("invoice_no"), "supplier": j.get("supplier"), "date": j.get("date"), "warnings": []}


def extract(data: bytes, filename: str, content_type: str) -> dict:
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise ServiceError(413, f"File too large (max {config.MAX_UPLOAD_MB} MB).")
    ct = (content_type or "").lower()
    if filename.lower().endswith(".pdf") or ct == "application/pdf":
        pdf_text, images = _pdf_text_or_images(data)
        if pdf_text:
            res = parse_text(pdf_text)
            return {**res, "provider": "pdf-text", "raw_text": pdf_text[:6000]}
        data, ct = images[0], "image/png"
        pages_note = "Scanned PDF: only the first page(s) were read."
    elif ct in IMG_TYPES or filename.lower().rsplit(".", 1)[-1] in ("jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"):
        ct = ct if ct in IMG_TYPES else "image/jpeg"
        pages_note = None
    else:
        raise ServiceError(415, "Upload a JPG, PNG, WEBP or PDF file.")
    warnings = []
    if config.GEMINI_API_KEY:
        try:
            res = _gemini(data, ct)
            res.update(provider=f"gemini:{config.GEMINI_MODEL}", raw_text=None)
            if pages_note: res["warnings"].append(pages_note)
            return res
        except Exception as e:  # fall through to Tesseract, but tell the user
            warnings.append(f"Gemini Vision failed ({type(e).__name__}); used Tesseract OCR instead.")
    text = _tesseract(data)
    res = parse_text(text)
    res.update(provider="tesseract", raw_text=text[:6000])
    res["warnings"] = warnings + ([pages_note] if pages_note else []) + res["warnings"] + (
        ["Tesseract reads printed text well but handwriting poorly — verify every line carefully."] if True else [])
    if not res["items"]:
        res["warnings"].append("No items could be read. Try a clearer, well-lit photo, or enter the items manually.")
    return res


# ---------------------------- matching -------------------------------------------------
_STOP = re.compile(rf"\b{UNIT_RX}\b|\b\d+\b", re.I)


def _norm(s: str) -> str:
    s = _STOP.sub(" ", (s or "").lower())
    s = re.sub(r"[^\w\s]|_", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def similarity(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    seq = SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / len(ta | tb) if ta | tb else 0
    contain = 0.85 if (a in b or b in a) and min(len(a), len(b)) >= 3 else 0
    return max(seq, 0.5 * seq + 0.5 * jac, contain)


def match_items(db, business, items):
    prods = list(db["products"].find({"business_id": business["_id"], "active": {"$ne": False}}))
    out = []
    for it in items:
        scored = []
        for p in prods:
            s = max(similarity(it["name"], p["name"]), 1.0 if (p.get("sku") and it["name"].strip().upper() == p["sku"]) or
                    (p.get("barcode") and it["name"].strip() == p["barcode"]) else 0)
            scored.append((s, p))
        scored.sort(key=lambda x: -x[0])
        cands = [{"product_id": p["_id"], "name": p["name"], "unit": p["unit"], "score": round(s, 2),
                  "selling_price": p["selling_price"], "cost_price": p.get("cost_price", 0), "stock": p.get("stock", 0)}
                 for s, p in scored[:3] if s >= 0.35]
        best = cands[0] if cands else None
        status = "unmatched"
        if best:
            status = "matched" if best["score"] >= 0.72 else "review" if best["score"] >= 0.5 else "unmatched"
        row = {**it, "match_status": status, "product_id": best["product_id"] if best and status != "unmatched" else None,
               "matched_name": best["name"] if best and status != "unmatched" else None, "candidates": cands}
        if status != "unmatched" and best:
            row["unit"] = row.get("unit") or best["unit"]
        out.append(row)
    return out


def scan(db, business, user, data: bytes, filename: str, content_type: str, kind: str):
    if kind not in ("sale", "purchase"):
        raise ServiceError(422, "kind must be 'sale' or 'purchase'.")
    res = extract(data, filename, content_type)
    items = match_items(db, business, res["items"])
    doc = {"_id": new_id(), "business_id": business["_id"], "kind": kind, "filename": filename, "provider": res["provider"],
           "status": "pending_review", "invoice_no": res.get("invoice_no"), "supplier": res.get("supplier"), "date": res.get("date"),
           "item_count": len(items), "created_by": user.get("name"), "created_at": now_iso()}
    db["scans"].insert_one(doc)
    sup = None
    if res.get("supplier"):
        s = db["suppliers"].find_one({"business_id": business["_id"], "name": {"$regex": re.escape(res["supplier"]), "$options": "i"}})
        sup = s["_id"] if s else None
    return {"scan_id": doc["_id"], "provider": res["provider"], "kind": kind, "invoice_no": res.get("invoice_no"),
            "supplier_name": res.get("supplier"), "supplier_id": sup, "date": res.get("date"), "items": items,
            "warnings": res.get("warnings", []), "raw_text": res.get("raw_text"),
            "needs_verification": True,
            "message": "Review and correct every line. Stock is NOT changed until you confirm."}
