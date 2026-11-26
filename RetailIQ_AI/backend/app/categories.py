"""Business-category registry.

ONE application, many business types: every category-specific behaviour (product fields,
units, feature switches, dashboard cards, festival 'family', copy and imagery keys) is
data in this file. Routes/services/UI read it; nothing is hard-wired per category.
"""
from __future__ import annotations
from app.services.utils import ServiceError, parse_date


def F(key, label, type="text", required=False, options=None, placeholder=None):
    d = {"key": key, "label": label, "type": type, "required": required}
    if options:
        d["options"] = options
    if placeholder:
        d["placeholder"] = placeholder
    return d


SIZES_APPAREL = ["XS", "S", "M", "L", "XL", "XXL", "Free Size"]
FOOT_SIZES = [str(x) for x in range(3, 14)]
FOOD_UNITS = ["pcs", "packet", "bottle", "box", "dozen", "kg", "g", "l", "ml"]
COUNT_UNITS = ["pcs", "packet", "box", "set", "pair"]

# feature flags
def feat(expiry=False, batch=False, festival=True, serial=False, variants=False, weight_units=False):
    return dict(expiry=expiry, batch=batch, festival=festival, serial=serial, variants=variants,
                weight_units=weight_units)


CATEGORIES: dict[str, dict] = {
    "grocery": dict(
        label="Grocery Store", icon="ShoppingBasket", accent="#0f9d7a", banner="grocery", family="grocery",
        description="Rice, oil, pulses, dairy, snacks & household essentials.",
        tagline="Fresh stock, happy customers.",
        welcome="Keep your shelves full and your customers smiling.",
        units=FOOD_UNITS, default_unit="kg", features=feat(expiry=True, batch=True, weight_units=True),
        suggested_categories=["Rice & Grains", "Pulses", "Oil & Ghee", "Spices", "Dairy", "Snacks", "Beverages", "Household", "Personal Care"],
        fields=[F("batch_no", "Batch number"), F("brand", "Brand")],
        dashboard=["sales_today", "low_stock", "expiring", "inventory_value", "buy_today"],
        product_examples=["Rice", "Toor Dal", "Sunflower Oil", "Sugar"],
    ),
    "supermarket": dict(
        label="Supermarket", icon="Store", accent="#1a73c8", banner="supermarket", family="grocery",
        description="Large-format store with many departments and brands.",
        tagline="Every aisle, always stocked.",
        welcome="Run every aisle with real-time numbers.",
        units=FOOD_UNITS, default_unit="pcs", features=feat(expiry=True, batch=True, weight_units=True),
        suggested_categories=["Staples", "Fresh Produce", "Dairy & Eggs", "Frozen", "Snacks", "Beverages", "Household", "Personal Care", "Baby Care"],
        fields=[F("brand", "Brand"), F("batch_no", "Batch number"), F("aisle", "Aisle")],
        dashboard=["sales_today", "low_stock", "expiring", "inventory_value", "buy_today"],
        product_examples=["Basmati Rice 5kg", "Milk 1L", "Detergent 1kg"],
    ),
    "fruits_veg": dict(
        label="Fruits & Vegetables Shop", icon="Apple", accent="#4caf50", banner="fruits_veg", family="grocery",
        description="Daily fresh produce with fast-moving, short-shelf-life stock.",
        tagline="Fresh today, sold today.",
        welcome="Track freshness and cut wastage.",
        units=["kg", "g", "pcs", "dozen", "packet"], default_unit="kg", features=feat(expiry=True, batch=False, weight_units=True),
        suggested_categories=["Vegetables", "Fruits", "Leafy Greens", "Exotic", "Cut & Packed"],
        fields=[F("origin", "Origin / farm"), F("grade", "Grade", "select", options=["A", "B", "C"])],
        dashboard=["sales_today", "low_stock", "expiring", "inventory_value", "buy_today"],
        product_examples=["Tomato", "Onion", "Banana"],
    ),
    "clothing": dict(
        label="Clothing / Dress Shop", icon="Shirt", accent="#d6458a", banner="clothing", family="fashion",
        description="Shirts, sarees, dresses & accessories with size and colour variants.",
        tagline="Style that sells itself.",
        welcome="See which styles, sizes and colours are moving.",
        units=["pcs", "set", "pair", "meter"], default_unit="pcs", features=feat(variants=True),
        suggested_categories=["Men", "Women", "Kids", "Sarees", "Ethnic Wear", "Accessories"],
        fields=[F("size", "Size", "select", True, SIZES_APPAREL), F("color", "Colour", "text", True),
                F("fabric", "Fabric"), F("brand", "Brand"), F("design", "Design / pattern")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Cotton Shirt", "Silk Saree", "Kids Frock"],
    ),
    "footwear": dict(
        label="Footwear Shop", icon="Footprints", accent="#e07a1f", banner="footwear", family="fashion",
        description="Shoes, sandals & slippers by size, colour and brand.",
        tagline="Every size, every step.",
        welcome="Know which sizes to restock before they run out.",
        units=["pair", "pcs"], default_unit="pair", features=feat(variants=True),
        suggested_categories=["Men", "Women", "Kids", "Sports", "Sandals", "Slippers", "Formal"],
        fields=[F("size", "Size (UK/India)", "select", True, FOOT_SIZES), F("color", "Colour", "text", True),
                F("brand", "Brand"), F("material", "Material")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Running Shoes", "Leather Sandals", "Rubber Slippers"],
    ),
    "electronics": dict(
        label="Electronics Shop", icon="Smartphone", accent="#3b5bdb", banner="electronics", family="electronics",
        description="Mobiles, laptops & accessories with serial numbers and warranty.",
        tagline="Powering your business.",
        welcome="Monitor high-value stock, warranty and fast movers.",
        units=["pcs", "set", "box"], default_unit="pcs", features=feat(serial=True),
        suggested_categories=["Mobiles", "Laptops", "Televisions", "Audio", "Accessories", "Appliances"],
        fields=[F("brand", "Brand", "text", True), F("model", "Model", "text", True),
                F("serial_no", "Serial / IMEI number"), F("warranty_months", "Warranty (months)", "number")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Smartphone 128GB", "USB-C Cable", "Bluetooth Speaker"],
    ),
    "pharmacy": dict(
        label="Pharmacy / Medical Shop", icon="Pill", accent="#0d9488", banner="pharmacy", family="pharmacy",
        description="Medicines & health products with batch and expiry control.",
        tagline="Care, on the shelf and on time.",
        welcome="Never sell an expired strip. Never miss a refill.",
        units=["strip", "pcs", "bottle", "box", "packet", "ml"], default_unit="strip", features=feat(expiry=True, batch=True),
        suggested_categories=["Tablets", "Syrups", "Injections", "First Aid", "Vitamins", "Baby Care", "Devices"],
        fields=[F("batch_no", "Batch number", "text", True), F("manufacturer", "Manufacturer"),
                F("generic_name", "Generic / salt"), F("schedule", "Schedule", "select", options=["OTC", "H", "H1", "X"])],
        dashboard=["sales_today", "low_stock", "expiring", "inventory_value", "buy_today"],
        product_examples=["Paracetamol 500mg", "Cough Syrup", "ORS Sachet"],
    ),
    "bakery": dict(
        label="Bakery", icon="Cake", accent="#c2762b", banner="bakery", family="bakery",
        description="Cakes, bread, biscuits and snacks with short shelf lives.",
        tagline="Baked fresh, sold fresh.",
        welcome="Bake what will sell — and waste less.",
        units=["pcs", "packet", "box", "kg", "g", "dozen"], default_unit="pcs", features=feat(expiry=True, batch=False, weight_units=True),
        suggested_categories=["Cakes", "Bread & Buns", "Biscuits", "Snacks", "Sweets", "Beverages"],
        fields=[F("mfg_date", "Manufacturing date", "date"), F("flavour", "Flavour")],
        dashboard=["sales_today", "low_stock", "expiring", "inventory_value", "buy_today"],
        product_examples=["Black Forest Cake", "Milk Bread", "Butter Biscuits"],
    ),
    "stationery": dict(
        label="Stationery Shop", icon="PenLine", accent="#7048e8", banner="stationery", family="stationery",
        description="Books, pens, paper and school & office supplies.",
        tagline="Everything for learning & work.",
        welcome="Be ready for school season and office rush.",
        units=COUNT_UNITS + ["meter"], default_unit="pcs", features=feat(),
        suggested_categories=["Notebooks", "Pens & Pencils", "Paper", "Art & Craft", "Files & Folders", "School Bags"],
        fields=[F("brand", "Brand"), F("pack_size", "Pack size"), F("color", "Colour")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Ruled Notebook", "Ball Pen (Blue)", "A4 Paper Ream"],
    ),
    "cosmetics": dict(
        label="Cosmetics & Beauty Shop", icon="Sparkles", accent="#c2255c", banner="cosmetics", family="cosmetics",
        description="Skincare, makeup and personal care with shade and expiry tracking.",
        tagline="Beauty, beautifully managed.",
        welcome="Track shades, expiry and bestsellers.",
        units=["pcs", "bottle", "packet", "box", "ml", "g"], default_unit="pcs", features=feat(expiry=True, batch=True),
        suggested_categories=["Skincare", "Makeup", "Hair Care", "Fragrance", "Bath & Body", "Tools"],
        fields=[F("brand", "Brand", "text", True), F("shade", "Shade / variant"), F("batch_no", "Batch number")],
        dashboard=["sales_today", "low_stock", "expiring", "inventory_value", "best_sellers"],
        product_examples=["Face Wash", "Lipstick", "Hair Oil"],
    ),
    "hardware": dict(
        label="Hardware Shop", icon="Hammer", accent="#546e7a", banner="hardware", family="hardware",
        description="Tools, electricals, plumbing and building materials.",
        tagline="Built to last, stocked to order.",
        welcome="Keep every fitting and fastener in stock.",
        units=["pcs", "kg", "meter", "box", "packet", "set", "l"], default_unit="pcs", features=feat(weight_units=True),
        suggested_categories=["Tools", "Electrical", "Plumbing", "Paints", "Fasteners", "Building Material"],
        fields=[F("brand", "Brand"), F("size_spec", "Size / specification"), F("material", "Material")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Hammer", "PVC Pipe 1in", "LED Bulb 9W"],
    ),
    "general": dict(
        label="General Retail Store", icon="Store", accent="#0e7490", banner="general", family="grocery",
        description="A flexible setup for mixed-merchandise shops.",
        tagline="Retail made simple.",
        welcome="One place for billing, stock and insight.",
        units=["pcs", "packet", "bottle", "box", "kg", "g", "l", "ml", "dozen", "set", "pair"], default_unit="pcs",
        features=feat(expiry=True, batch=True, weight_units=True),
        suggested_categories=["General", "Household", "Gifts", "Toys", "Utensils"],
        fields=[F("brand", "Brand")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Water Bottle", "Plastic Bucket", "Toy Car"],
    ),
    "other": dict(
        label="Other", icon="Boxes", accent="#475569", banner="general", family="grocery",
        description="Any other retail business — configure it your way.",
        tagline="Your business, your way.",
        welcome="Track stock and sales for your business.",
        units=["pcs", "packet", "bottle", "box", "kg", "g", "l", "ml", "dozen", "set", "pair", "meter"], default_unit="pcs",
        features=feat(expiry=True, batch=True, weight_units=True),
        suggested_categories=["General"],
        fields=[F("brand", "Brand"), F("notes", "Details")],
        dashboard=["sales_today", "low_stock", "inventory_value", "best_sellers", "buy_today"],
        product_examples=["Item A", "Item B"],
    ),
}

DEFAULT_CATEGORY = "grocery"


def get_category(key: str | None) -> dict:
    return CATEGORIES.get(key or DEFAULT_CATEGORY) or CATEGORIES[DEFAULT_CATEGORY]


def public_config(key: str) -> dict:
    c = dict(get_category(key))
    c["key"] = key if key in CATEGORIES else DEFAULT_CATEGORY
    c["banner_url"] = f"/assets/banners/{c['banner']}.svg"
    return c


def public_catalog() -> list[dict]:
    """Light-weight list for the signup category picker (no auth needed)."""
    return [{"key": k, "label": v["label"], "icon": v["icon"], "accent": v["accent"],
             "description": v["description"], "image_url": f"/assets/categories/{k}.svg"}
            for k, v in CATEGORIES.items()]


def validate_attributes(category_key: str, attrs: dict | None) -> dict:
    """Validate/normalise category-specific product attributes. Unknown keys are dropped."""
    attrs = attrs or {}
    out: dict = {}
    for f in get_category(category_key)["fields"]:
        v = attrs.get(f["key"])
        empty = v is None or (isinstance(v, str) and not v.strip())
        if empty:
            if f["required"]:
                raise ServiceError(422, f"{f['label']} is required for this business type.", "attribute_required")
            continue
        t = f["type"]
        if t == "number":
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise ServiceError(422, f"{f['label']} must be a number.")
            v = int(v) if v == int(v) else v
        elif t == "date":
            v = parse_date(v, f["label"]).isoformat()
        elif t == "select":
            v = str(v).strip()
            if f.get("options") and v not in f["options"]:
                raise ServiceError(422, f"{f['label']} must be one of: {', '.join(f['options'])}.")
        else:
            v = str(v).strip()[:120]
        out[f["key"]] = v
    return out
