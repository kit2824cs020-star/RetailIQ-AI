"use client";
import { useEffect, useMemo, useState } from "react";
import { Trash2, Plus, ScanLine, ReceiptText, Minus } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import ReceiptModal from "@/components/Receipt";
import ScanReview from "@/components/ScanReview";
import { Alert, Card, Empty, PageHeader, ProductThumb, SearchBox, useToast } from "@/components/ui";
import { entryUnits, inr, num, unitLabel } from "@/lib/format";

const toBase = (qty, from, to) => {
  const F = { kg: ["m", 1000], g: ["m", 1], l: ["v", 1000], ml: ["v", 1] };
  if (!from || from === to) return Number(qty);
  return F[from] && F[to] && F[from][0] === F[to][0] ? Number(qty) * F[from][1] / F[to][1] : Number(qty);
};

export default function Billing() {
  const { business } = useAuth();
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [results, setResults] = useState([]);
  const [all, setAll] = useState([]);
  const [cart, setCart] = useState([]);
  const [disc, setDisc] = useState({ value: "", type: "amount" });
  const [taxRate, setTaxRate] = useState(business.settings?.tax_rate ?? 0);
  const [cust, setCust] = useState({ name: "", phone: "" });
  const [pay, setPay] = useState("cash");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [scan, setScan] = useState(false);
  const [scanId, setScanId] = useState(null);

  useEffect(() => { api("/products", { params: { page_size: 200 } }).then((r) => setAll(r.items)).catch(() => {}); }, [receipt]);
  useEffect(() => {
    const t = setTimeout(() => api("/products", { params: { search, page_size: 30 } }).then((r) => setResults(r.items)).catch(() => {}), 200);
    return () => clearTimeout(t);
  }, [search, receipt]);

  function add(p, qty = 1, unit, price) {
    setCart((c) => {
      const i = c.findIndex((l) => l.product.id === p.id && l.unit === (unit || p.unit));
      if (i >= 0) { const n = [...c]; n[i] = { ...n[i], qty: Number(n[i].qty) + Number(qty) }; return n; }
      return [...c, { product: p, qty, unit: unit || p.unit, price: price ?? "" }];
    });
  }
  const upd = (i, patch) => setCart((c) => c.map((l, k) => (k === i ? { ...l, ...patch } : l)));

  const calc = useMemo(() => {
    const lines = cart.map((l) => {
      const price = l.price === "" ? l.product.selling_price : Number(l.price);
      const baseQty = toBase(l.qty || 0, l.unit, l.product.unit);
      return { ...l, baseQty, unitPrice: price, total: Math.round(baseQty * price * 100) / 100 };
    });
    const subtotal = lines.reduce((s, l) => s + l.total, 0);
    const dv = Number(disc.value || 0);
    const discount = disc.type === "percent" ? subtotal * Math.min(dv, 100) / 100 : Math.min(dv, subtotal);
    let tax = 0;
    lines.forEach((l) => { const share = subtotal ? l.total / subtotal : 0; const rate = l.product.tax_rate ?? Number(taxRate || 0); tax += (l.total - discount * share) * rate / 100; });
    return { lines, subtotal, discount, tax, total: subtotal - discount + tax };
  }, [cart, disc, taxRate]);

  const need = {};
  calc.lines.forEach((l) => { need[l.product.id] = (need[l.product.id] || 0) + l.baseQty; });
  const short = calc.lines.filter((l) => need[l.product.id] > l.product.stock + 1e-9);

  async function confirm() {
    setErr("");
    if (!cart.length) return setErr("Add at least one product.");
    if (cart.some((l) => !(Number(l.qty) > 0))) return setErr("Every line needs a quantity greater than 0.");
    if (short.length) return setErr(`Not enough stock for ${short[0].product.name} (available ${num(short[0].product.stock)} ${unitLabel(short[0].product.unit)}).`);
    setBusy(true);
    try {
      const bill = await api("/billing", { method: "POST", body: {
        items: cart.map((l) => ({ product_id: l.product.id, quantity: Number(l.qty), unit: l.unit, unit_price: l.price === "" ? undefined : Number(l.price) })),
        discount: Number(disc.value || 0), discount_type: disc.type, tax_rate: Number(taxRate || 0), payment_method: pay,
        customer_name: cust.name, customer_phone: cust.phone, scan_id: scanId || undefined } });
      setReceipt(bill); setCart([]); setDisc({ value: "", type: "amount" }); setCust({ name: "", phone: "" }); setScanId(null);
      toast(`Bill ${bill.bill_no} confirmed — stock updated`);
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }

  return (
    <>
      <PageHeader title="POS Billing" subtitle="Search a product, type the quantity, confirm — stock is deducted automatically.">
        <button className="btn sec" onClick={() => setScan(true)}><ScanLine size={17} />Scan handwritten bill</button>
      </PageHeader>
      <div className="grid g-pos">
        <Card title="Products" flush>
          <div className="card-b"><SearchBox value={search} onChange={setSearch} placeholder="Type a product name…" /></div>
          <div className="pos-results" style={{ margin: "0 18px 18px" }}>
            {results.length === 0 ? <Empty title="No products found" text="Add products in the Products page first." /> : results.map((p) => (
              <div key={p.id} className="pos-item" style={{ opacity: p.stock <= 0 ? .5 : 1 }} onClick={() => p.stock > 0 ? add(p) : toast(`${p.name} is out of stock`, "bad")}>
                <ProductThumb name={p.name} image={p.image_url} color={business.config.accent} />
                <div className="grow"><b>{p.name}</b><div className="small muted">{inr(p.selling_price)} / {unitLabel(p.unit)}{Object.values(p.attributes || {}).length ? " · " + Object.values(p.attributes).slice(0, 2).join(", ") : ""}</div></div>
                <div className="right small"><b>{num(p.stock)}</b> {unitLabel(p.unit)}<div className="muted">in stock</div></div><Plus size={18} color="var(--brand)" />
              </div>))}
          </div>
        </Card>

        <Card title={`Current bill${cart.length ? ` (${cart.length})` : ""}`}>
          <div className="col">
            {err && <Alert tone="bad">{err}</Alert>}
            {cart.length === 0 ? <Empty icon={ReceiptText} title="Bill is empty" text="Pick products on the left to start billing." /> : (
              <div>{calc.lines.map((l, i) => (
                <div key={i} className="cart-line">
                  <div><b>{l.product.name}</b><div className="small muted">{inr(l.unitPrice)}/{unitLabel(l.product.unit)} · stock {num(l.product.stock)}</div></div>
                  <input className="input" type="number" min="0" step="any" value={l.qty} onChange={(e) => upd(i, { qty: e.target.value })} aria-label="Quantity" />
                  <select className="select" value={l.unit} onChange={(e) => upd(i, { unit: e.target.value })}>{entryUnits(l.product.unit).map((u) => <option key={u} value={u}>{unitLabel(u)}</option>)}</select>
                  <div className="right bold lt">{inr(l.total)}</div>
                  <button className="icon-btn" onClick={() => setCart(cart.filter((_, k) => k !== i))} aria-label="Remove"><Trash2 size={16} /></button>
                </div>))}</div>)}
            {short.length > 0 && <Alert tone="warn">Insufficient stock: {short.map((l) => l.product.name).join(", ")}</Alert>}

            {cart.length > 0 && <>
              <div className="form-grid">
                <div className="field"><label>Discount</label><div className="row"><input className="input" type="number" min="0" value={disc.value} onChange={(e) => setDisc({ ...disc, value: e.target.value })} />
                  <select className="select" style={{ width: 90 }} value={disc.type} onChange={(e) => setDisc({ ...disc, type: e.target.value })}><option value="amount">₹</option><option value="percent">%</option></select></div></div>
                <div className="field"><label>Tax rate %</label><input className="input" type="number" min="0" max="100" value={taxRate} onChange={(e) => setTaxRate(e.target.value)} /></div>
                <div className="field"><label>Customer (optional)</label><input className="input" value={cust.name} onChange={(e) => setCust({ ...cust, name: e.target.value })} placeholder="Name" /></div>
                <div className="field"><label>Payment</label><select className="select" value={pay} onChange={(e) => setPay(e.target.value)}><option value="cash">Cash</option><option value="upi">UPI</option><option value="card">Card</option><option value="credit">Credit (udhar)</option></select></div>
              </div>
              <div className="totals">
                <div><span>Subtotal</span><b>{inr(calc.subtotal)}</b></div>
                {calc.discount > 0 && <div><span>Discount</span><b>− {inr(calc.discount)}</b></div>}
                {calc.tax > 0 && <div><span>Tax</span><b>{inr(calc.tax)}</b></div>}
                <div className="grand"><span>Total</span><span>{inr(calc.total)}</span></div>
              </div>
              <button className="btn lg block" onClick={confirm} disabled={busy || short.length > 0}>{busy ? "Confirming…" : "Confirm bill & print receipt"}</button>
              <button className="btn ghost block" onClick={() => { setCart([]); setErr(""); }}>Clear bill</button>
            </>}
          </div>
        </Card>
      </div>

      {scan && <ScanReview kind="sale" products={all} onClose={() => setScan(false)} onUse={(rows, meta) => {
        rows.forEach((r) => { const p = all.find((x) => x.id === r.product_id); if (p) add(p, Number(r.quantity), r.unit || p.unit, r.price === "" ? "" : Number(r.price)); });
        setScanId(meta.scan_id); setScan(false); toast("Scanned items added — review the bill, then confirm.");
      }} />}
      {receipt && <ReceiptModal bill={receipt} business={business} onClose={() => setReceipt(null)} />}
    </>
  );
}
