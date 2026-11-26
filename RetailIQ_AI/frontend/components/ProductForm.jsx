"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { Alert, Field, Modal, useToast } from "@/components/ui";
import { unitLabel } from "@/lib/format";

const EMPTY = { name: "", category: "", sku: "", barcode: "", unit: "", selling_price: "", cost_price: "", stock: "", min_stock: "", supplier_id: "", shelf_id: "",
  lead_time_days: 2, tax_rate: "", expiry_date: "", image_url: "", notes: "", attributes: {} };

export default function ProductForm({ meta, product, onClose, onSaved }) {
  const cfg = meta.config;
  const editing = !!product?.id;
  const [f, setF] = useState(() => ({ ...EMPTY, unit: cfg.default_unit, ...(product ? { ...product, supplier_id: product.supplier_id || "", shelf_id: product.shelf_id || "",
    tax_rate: product.tax_rate ?? "", expiry_date: product.expiry_date || "", image_url: product.image_url || "", barcode: product.barcode || "", attributes: product.attributes || {} } : {}) }));
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const toast = useToast();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const setAttr = (k, v) => setF({ ...f, attributes: { ...f.attributes, [k]: v } });

  async function save() {
    setErr("");
    if (!f.name.trim()) return setErr("Product name is required.");
    if (f.selling_price === "" || Number(f.selling_price) < 0) return setErr("Enter a valid selling price.");
    const body = { name: f.name, category: f.category || "General", sku: f.sku || undefined, barcode: f.barcode, unit: f.unit,
      selling_price: Number(f.selling_price), cost_price: Number(f.cost_price || 0), min_stock: Number(f.min_stock || 0),
      supplier_id: f.supplier_id || null, shelf_id: f.shelf_id || null, lead_time_days: Number(f.lead_time_days || 2),
      tax_rate: f.tax_rate === "" ? null : Number(f.tax_rate), expiry_date: cfg.features.expiry ? (f.expiry_date || null) : null,
      image_url: f.image_url, notes: f.notes, attributes: f.attributes };
    if (!editing) body.stock = Number(f.stock || 0);
    setBusy(true);
    try {
      const saved = await api(editing ? `/products/${product.id}` : "/products", { method: editing ? "PUT" : "POST", body });
      toast(editing ? "Product updated" : "Product added"); onSaved(saved);
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  return (
    <Modal size="wide" title={editing ? `Update product — ${product.name}` : "Add product"} onClose={onClose}
      footer={<><button className="btn sec" onClick={onClose}>Cancel</button><button className="btn" onClick={save} disabled={busy}>{busy ? "Saving…" : editing ? "Update product" : "Add product"}</button></>}>
      <div className="col gap-l">
        {err && <Alert tone="bad">{err}</Alert>}
        <div className="form-grid">
          <Field full label="Product name *"><input className="input" value={f.name} onChange={set("name")} placeholder={cfg.product_examples?.[0]} autoFocus /></Field>
          <Field label="Category"><input className="input" list="cats" value={f.category} onChange={set("category")} /><datalist id="cats">{meta.categories.map((c) => <option key={c} value={c} />)}</datalist></Field>
          <Field label="Unit *" hint={cfg.features.weight_units ? "Weight/volume units can be billed in smaller units (e.g. g for kg)" : undefined}>
            <select className="select" value={f.unit} onChange={set("unit")}>{cfg.units.map((u) => <option key={u} value={u}>{unitLabel(u)}</option>)}</select></Field>
          <Field label="Purchase price (per unit) ₹"><input className="input" type="number" min="0" step="0.01" value={f.cost_price} onChange={set("cost_price")} /></Field>
          <Field label="Selling price (per unit) ₹ *"><input className="input" type="number" min="0" step="0.01" value={f.selling_price} onChange={set("selling_price")} /></Field>
          {!editing && <Field label="Opening stock" hint="Recorded in the stock ledger"><input className="input" type="number" min="0" step="any" value={f.stock} onChange={set("stock")} /></Field>}
          <Field label="Minimum stock (alert level)"><input className="input" type="number" min="0" step="any" value={f.min_stock} onChange={set("min_stock")} /></Field>
        </div>

        {cfg.fields.length > 0 && <>
          <h4>{cfg.label} details</h4>
          <div className="form-grid">
            {cfg.fields.map((fl) => (
              <Field key={fl.key} label={`${fl.label}${fl.required ? " *" : ""}`}>
                {fl.type === "select" ? <select className="select" value={f.attributes[fl.key] || ""} onChange={(e) => setAttr(fl.key, e.target.value)}><option value="">Select…</option>{fl.options.map((o) => <option key={o}>{o}</option>)}</select>
                  : <input className="input" type={fl.type === "number" ? "number" : fl.type === "date" ? "date" : "text"} value={f.attributes[fl.key] ?? ""} onChange={(e) => setAttr(fl.key, e.target.value)} placeholder={fl.placeholder} />}
              </Field>))}
          </div></>}

        <h4>Stock &amp; supply</h4>
        <div className="form-grid">
          {cfg.features.expiry && <Field label="Expiry date"><input className="input" type="date" value={f.expiry_date} onChange={set("expiry_date")} /></Field>}
          <Field label="Supplier"><select className="select" value={f.supplier_id} onChange={set("supplier_id")}><option value="">— none —</option>{meta.suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
          <Field label="Supplier lead time (days)"><input className="input" type="number" min="0" value={f.lead_time_days} onChange={set("lead_time_days")} /></Field>
          <Field label="Shelf"><select className="select" value={f.shelf_id} onChange={set("shelf_id")}><option value="">— unassigned —</option>{meta.shelves.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
          <Field label="SKU" hint="Leave blank to auto-generate"><input className="input" value={f.sku} onChange={set("sku")} /></Field>
          <Field label="Barcode"><input className="input" value={f.barcode} onChange={set("barcode")} /></Field>
          <Field label="Tax rate % (GST)" hint="Blank = use the bill's default rate"><input className="input" type="number" min="0" max="100" step="0.01" value={f.tax_rate} onChange={set("tax_rate")} /></Field>
          <Field label="Image URL (optional)"><input className="input" value={f.image_url} onChange={set("image_url")} placeholder="https://…" /></Field>
        </div>
      </div>
    </Modal>
  );
}
