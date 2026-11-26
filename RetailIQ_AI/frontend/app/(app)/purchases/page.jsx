"use client";
import { useCallback, useEffect, useState } from "react";
import { Plus, ScanLine, Trash2, PackageCheck, XCircle, ClipboardList } from "lucide-react";
import { api } from "@/lib/api";
import ScanReview from "@/components/ScanReview";
import { Alert, Badge, Card, Empty, Field, Modal, PageHeader, Pager, Spinner, Tabs, useLoad, useToast } from "@/components/ui";
import { entryUnits, fdate, inr, num, todayIso, unitLabel } from "@/lib/format";
import { useAuth } from "@/components/AuthProvider";

export default function Purchases() {
  const { business } = useAuth();
  const cfg = business.config;
  const toast = useToast();
  const [tab, setTab] = useState("received");
  const [page, setPage] = useState(1);
  const [list, setList] = useState(null);
  const meta = useLoad(() => Promise.all([api("/products", { params: { page_size: 200 } }), api("/suppliers")]).then(([p, s]) => ({ products: p.items, suppliers: s })), []);
  const [form, setForm] = useState(null); const [scan, setScan] = useState(false);

  const load = useCallback(() => api("/purchases", { params: { status: tab, page, page_size: 12 } }).then(setList).catch((e) => toast(e.message, "bad")), [tab, page, toast]);
  useEffect(() => { load(); }, [load]);
  const act = async (id, what) => { try { await api(`/purchases/${id}/${what}`, { method: "POST" }); toast(what === "receive" ? "Received — stock added" : "Order cancelled"); load(); meta.reload(); } catch (e) { toast(e.message, "bad"); } };

  return (
    <>
      <PageHeader title="Purchases" subtitle="Record supplier deliveries — stock is added when a purchase is confirmed.">
        <button className="btn sec" onClick={() => setScan(true)} disabled={!meta.data}><ScanLine size={17} />Scan supplier invoice</button>
        <button className="btn" onClick={() => setForm({ lines: [] })} disabled={!meta.data}><Plus size={17} />New purchase</button>
      </PageHeader>
      <div style={{ marginBottom: 14 }}><Tabs value={tab} onChange={(t) => { setTab(t); setPage(1); }} items={[{ value: "received", label: "Received" }, { value: "ordered", label: "Open orders (PO)" }, { value: "cancelled", label: "Cancelled" }]} /></div>
      <Card flush>
        {!list ? <Spinner /> : list.total === 0 ? <Empty icon={ClipboardList} title="Nothing here yet" text="Use “New purchase” to record stock received from a supplier." /> :
          <div className="table-wrap"><table className="t"><thead><tr><th>Purchase</th><th>Date</th><th>Supplier</th><th>Invoice</th><th>Items</th><th className="r">Total</th><th /></tr></thead>
            <tbody>{list.items.map((p) => (
              <tr key={p.id}><td><b>{p.po_no}</b>{p.source === "scan" && <> <Badge tone="info">scanned</Badge></>}</td><td>{fdate(p.date)}{p.expected_date && p.status === "ordered" && <div className="small muted">due {fdate(p.expected_date)}</div>}</td>
                <td>{p.supplier_name || "—"}</td><td>{p.invoice_no || "—"}</td>
                <td className="small">{p.items.slice(0, 3).map((i) => `${i.name} ×${num(i.entered_quantity)} ${unitLabel(i.entered_unit)}`).join(", ")}{p.items.length > 3 ? ` +${p.items.length - 3}` : ""}</td>
                <td className="r mono bold">{inr(p.total)}</td>
                <td className="r nowrap">{p.status === "ordered" && <><button className="btn sm" onClick={() => act(p.id, "receive")}><PackageCheck size={14} />Receive</button> <button className="icon-btn" title="Cancel order" onClick={() => act(p.id, "cancel")}><XCircle size={16} /></button></>}</td></tr>))}</tbody></table></div>}
        {list && list.total > 0 && <>{tab === "received" && <div className="pager"><span>Total received: <b>{inr(list.sum_total)}</b></span></div>}<Pager page={list.page} pages={list.pages} total={list.total} onPage={setPage} label="purchases" /></>}
      </Card>
      {scan && <ScanReview kind="purchase" products={meta.data.products} onClose={() => setScan(false)} onUse={(rows, m) => {
        setScan(false);
        setForm({ supplier_id: m.supplier_id || "", invoice_no: m.invoice_no || "", date: m.date || todayIso(), scan_id: m.scan_id,
          lines: rows.map((r) => ({ product_id: r.product_id, quantity: r.quantity, unit: r.unit, unit_cost: r.price, batch_no: "", expiry_date: "" })) });
      }} />}
      {form && meta.data && <PurchaseForm cfg={cfg} init={form} products={meta.data.products} suppliers={meta.data.suppliers} onClose={() => setForm(null)} onSaved={(po) => { setForm(null); toast(po.status === "received" ? `${po.po_no} saved — stock added` : `${po.po_no} order placed`); load(); meta.reload(); }} />}
    </>
  );
}

function PurchaseForm({ cfg, init, products, suppliers, onClose, onSaved }) {
  const [f, setF] = useState({ supplier_id: "", invoice_no: "", date: todayIso(), expected_date: "", notes: "", tax: "", other: "", mode: "received", ...init });
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const byId = Object.fromEntries(products.map((p) => [p.id, p]));
  const setLine = (i, patch) => setF({ ...f, lines: f.lines.map((l, k) => (k === i ? { ...l, ...patch } : l)) });
  const add = () => setF({ ...f, lines: [...f.lines, { product_id: "", quantity: "", unit: "", unit_cost: "", batch_no: "", expiry_date: "" }] });
  const subtotal = f.lines.reduce((s, l) => s + Number(l.quantity || 0) * Number(l.unit_cost || 0), 0);
  const total = subtotal + Number(f.tax || 0) + Number(f.other || 0);

  async function save() {
    setErr("");
    const lines = f.lines.filter((l) => l.product_id);
    if (!lines.length) return setErr("Add at least one product.");
    for (const l of lines) if (!(Number(l.quantity) > 0) || l.unit_cost === "" || Number(l.unit_cost) < 0) return setErr(`Enter quantity and purchase price for ${byId[l.product_id].name}.`);
    setBusy(true);
    try {
      onSaved(await api("/purchases", { method: "POST", body: { supplier_id: f.supplier_id || undefined, invoice_no: f.invoice_no, date: f.date, expected_date: f.expected_date || undefined,
        status: f.mode, tax: Number(f.tax || 0), other_charges: Number(f.other || 0), notes: f.notes, scan_id: f.scan_id,
        items: lines.map((l) => ({ product_id: l.product_id, quantity: Number(l.quantity), unit: l.unit || byId[l.product_id].unit, unit_cost: Number(l.unit_cost), batch_no: l.batch_no || undefined, expiry_date: l.expiry_date || undefined })) } }));
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  return (
    <Modal size="wide" title="New purchase" onClose={onClose} footer={<><span className="grow bold">Total {inr(total)}</span><button className="btn sec" onClick={onClose}>Cancel</button>
      <button className="btn" onClick={save} disabled={busy}>{busy ? "Saving…" : f.mode === "received" ? "Add purchase & update stock" : "Place order"}</button></>}>
      <div className="col gap-l">
        {err && <Alert tone="bad">{err}</Alert>}
        {f.scan_id && <Alert tone="ok">Lines came from a scanned document — verify quantities and prices before saving.</Alert>}
        <div className="form-grid">
          <Field label="Supplier"><select className="select" value={f.supplier_id} onChange={(e) => setF({ ...f, supplier_id: e.target.value })}><option value="">— select —</option>{suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
          <Field label="Invoice number"><input className="input" value={f.invoice_no} onChange={(e) => setF({ ...f, invoice_no: e.target.value })} /></Field>
          <Field label="Purchase date"><input className="input" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} /></Field>
          <Field label="Type"><select className="select" value={f.mode} onChange={(e) => setF({ ...f, mode: e.target.value })}><option value="received">Goods received now (adds stock)</option><option value="ordered">Purchase order (stock added on receipt)</option></select></Field>
          {f.mode === "ordered" && <Field label="Expected delivery"><input className="input" type="date" value={f.expected_date} onChange={(e) => setF({ ...f, expected_date: e.target.value })} /></Field>}
        </div>
        <div className="table-wrap"><table className="t"><thead><tr><th>Product</th><th style={{ width: 100 }}>Qty</th><th style={{ width: 100 }}>Unit</th><th style={{ width: 120 }}>Price / unit ₹</th>{cfg.features.expiry && <th style={{ width: 150 }}>Expiry</th>}<th className="r">Amount</th><th /></tr></thead>
          <tbody>{f.lines.map((l, i) => { const p = byId[l.product_id]; return (
            <tr key={i}><td><select className="select" value={l.product_id} onChange={(e) => setLine(i, { product_id: e.target.value, unit: byId[e.target.value]?.unit, unit_cost: l.unit_cost || byId[e.target.value]?.cost_price || "" })}><option value="">Select product…</option>{products.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></td>
              <td><input className="input" type="number" min="0" step="any" value={l.quantity} onChange={(e) => setLine(i, { quantity: e.target.value })} /></td>
              <td><select className="select" value={l.unit || p?.unit || ""} onChange={(e) => setLine(i, { unit: e.target.value })} disabled={!p}>{(p ? entryUnits(p.unit) : []).map((u) => <option key={u} value={u}>{unitLabel(u)}</option>)}</select></td>
              <td><input className="input" type="number" min="0" step="any" value={l.unit_cost} onChange={(e) => setLine(i, { unit_cost: e.target.value })} /></td>
              {cfg.features.expiry && <td><input className="input" type="date" value={l.expiry_date} onChange={(e) => setLine(i, { expiry_date: e.target.value })} /></td>}
              <td className="r mono">{inr(Number(l.quantity || 0) * Number(l.unit_cost || 0))}</td>
              <td><button className="icon-btn" onClick={() => setF({ ...f, lines: f.lines.filter((_, k) => k !== i) })}><Trash2 size={16} /></button></td></tr>); })}</tbody></table></div>
        <div><button className="btn sec sm" onClick={add}><Plus size={14} />Add product line</button></div>
        <div className="form-grid"><Field label="Tax / GST amount ₹"><input className="input" type="number" min="0" value={f.tax} onChange={(e) => setF({ ...f, tax: e.target.value })} /></Field>
          <Field label="Other charges ₹ (freight etc.)"><input className="input" type="number" min="0" value={f.other} onChange={(e) => setF({ ...f, other: e.target.value })} /></Field></div>
      </div>
    </Modal>
  );
}
