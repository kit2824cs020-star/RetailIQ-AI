"use client";
import { useCallback, useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from "recharts";
import { Boxes, IndianRupee, AlertTriangle, PackageX, Hourglass, SlidersHorizontal, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Alert, Badge, Card, Empty, Field, Modal, PageHeader, Pager, Spinner, Stat, Tabs, useLoad, useToast } from "@/components/ui";
import { fdate, ftime, inr, inrC, num, unitLabel } from "@/lib/format";

const MT = { SALE: ["Sale", "info"], PURCHASE: ["Purchase", "ok"], ADJUSTMENT: ["Adjustment", "warn"], OPENING: ["Opening", ""], VOID: ["Void restore", "brand"] };

export default function Inventory() {
  const { business } = useAuth();
  const cfg = business.config;
  const toast = useToast();
  const [tab, setTab] = useState("overview");
  const { data, loading, reload } = useLoad(() => api("/inventory/summary"), []);
  const [adj, setAdj] = useState(false);

  return (
    <>
      <PageHeader title="Inventory" subtitle="Live stock, valuation, alerts and the full movement ledger — updated by every bill, purchase and adjustment.">
        <button className="btn" onClick={() => setAdj(true)}><SlidersHorizontal size={17} />Adjust stock</button></PageHeader>
      {loading || !data ? <Spinner /> : <>
        <div className="grid g4" style={{ marginBottom: 18 }}>
          <Stat icon={IndianRupee} label="Stock value (cost)" value={inr(data.cost_value, 0)} sub={`${data.total_products} products · ${num(data.total_units, 0)} units`} />
          <Stat icon={TrendingUp} tone="ok" label="Value at selling price" value={inr(data.retail_value, 0)} sub={`Potential margin ${inr(data.potential_margin, 0)}`} />
          <Stat icon={AlertTriangle} tone="warn" label="Low / out of stock" value={`${data.low_stock_count} / ${data.out_of_stock_count}`} sub="below minimum level" />
          {cfg.features.expiry ? <Stat icon={Hourglass} tone="bad" label="Expiring / expired" value={`${data.expiring_count} / ${data.expired_count}`} sub={`${inr(data.expiry_risk_value, 0)} at risk`} /> : <Stat icon={Boxes} tone="blue" label="Categories" value={data.by_category.length} />}
        </div>
        <div style={{ marginBottom: 14 }}><Tabs value={tab} onChange={setTab} items={[{ value: "overview", label: "Overview" }, { value: "alerts", label: "Alerts" }, { value: "ledger", label: "Stock ledger" }]} /></div>

        {tab === "overview" && <div className="grid g-side">
          <Card title="Stock value by category">{data.by_category.length === 0 ? <Empty title="No stock yet" /> :
            <div className="chart-box"><ResponsiveContainer><BarChart data={data.by_category}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="category" fontSize={12} interval={0} angle={-15} height={55} textAnchor="end" /><YAxis fontSize={12} tickFormatter={inrC} width={55} /><Tooltip formatter={(v) => inr(v)} /><Legend />
              <Bar dataKey="cost_value" name="At cost" fill="#0e9f8e" radius={[6, 6, 0, 0]} /><Bar dataKey="retail_value" name="At selling price" fill="#2563eb" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>}</Card>
          <Card title="Category summary" flush><table className="t"><thead><tr><th>Category</th><th className="r">Items</th><th className="r">Value</th></tr></thead><tbody>{data.by_category.map((c) => <tr key={c.category}><td>{c.category}</td><td className="r">{c.products}</td><td className="r mono">{inr(c.cost_value, 0)}</td></tr>)}</tbody></table></Card></div>}

        {tab === "alerts" && <div className="grid g2">
          <Card title="Out of stock" flush>{data.out_of_stock.length === 0 ? <Empty title="Nothing is out of stock" /> : <AlertTable rows={data.out_of_stock} />}</Card>
          <Card title="Low stock" flush>{data.low_stock.length === 0 ? <Empty title="No low-stock items" /> : <AlertTable rows={data.low_stock} />}</Card>
          {cfg.features.expiry && <><Card title="Expiring soon" flush>{data.expiring_soon.length === 0 ? <Empty title="No near-expiry stock" /> : <AlertTable rows={data.expiring_soon} expiry />}</Card>
            <Card title="Expired (still in stock)" flush>{data.expired.length === 0 ? <Empty title="No expired stock" /> : <AlertTable rows={data.expired} expiry />}</Card></>}
        </div>}
        {tab === "ledger" && <Ledger />}
      </>}
      {adj && <AdjustModal onClose={() => setAdj(false)} onDone={() => { setAdj(false); reload(); toast("Stock adjusted"); }} />}
    </>
  );
}

const AlertTable = ({ rows, expiry }) => (
  <div className="table-wrap"><table className="t"><thead><tr><th>Product</th><th className="r">Stock</th><th>{expiry ? "Expiry" : "Supplier"}</th></tr></thead>
    <tbody>{rows.map((p) => <tr key={p.id}><td><b>{p.name}</b><div className="small muted">{p.shelf_name || "No shelf"}</div></td><td className="r">{num(p.stock)} {unitLabel(p.unit)}{!expiry && <div className="small muted">min {num(p.min_stock)}</div>}</td>
      <td>{expiry ? <>{fdate(p.expiry_date)} <Badge tone={p.days_to_expiry < 0 ? "bad" : "warn"}>{p.days_to_expiry < 0 ? `${-p.days_to_expiry}d ago` : `${p.days_to_expiry}d`}</Badge></> : p.supplier_name || "—"}</td></tr>)}</tbody></table></div>
);

function Ledger() {
  const [q, setQ] = useState({ product_id: "", type: "", page: 1 });
  const [data, setData] = useState(null);
  const prods = useLoad(() => api("/products", { params: { page_size: 200 } }), []);
  useEffect(() => { api("/inventory/movements", { params: { ...q, page_size: 20 } }).then(setData).catch(() => {}); }, [q]);
  return (
    <Card flush>
      <div className="card-b row wrap" style={{ borderBottom: "1px solid var(--line)" }}>
        <select className="select" style={{ width: 240 }} value={q.product_id} onChange={(e) => setQ({ ...q, product_id: e.target.value, page: 1 })}><option value="">All products</option>{prods.data?.items.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
        <select className="select" style={{ width: 170 }} value={q.type} onChange={(e) => setQ({ ...q, type: e.target.value, page: 1 })}><option value="">All movements</option>{Object.entries(MT).map(([k, v]) => <option key={k} value={k}>{v[0]}</option>)}</select></div>
      {!data ? <Spinner /> : data.total === 0 ? <Empty title="No movements" /> : <div className="table-wrap"><table className="t"><thead><tr><th>When</th><th>Product</th><th>Type</th><th>Reference</th><th className="r">Change</th><th className="r">Balance</th></tr></thead>
        <tbody>{data.items.map((m) => <tr key={m.id}><td>{ftime(m.created_at)}</td><td><b>{m.product_name}</b></td><td><Badge tone={MT[m.type]?.[1]}>{MT[m.type]?.[0] || m.type}</Badge></td><td className="small">{m.ref_no || "—"}{m.note && <div className="muted">{m.note}</div>}</td>
          <td className="r mono bold" style={{ color: m.qty_change < 0 ? "var(--bad)" : "var(--ok)" }}>{m.qty_change > 0 ? "+" : ""}{num(m.qty_change, 3)} {unitLabel(m.unit)}</td><td className="r mono">{num(m.balance_after, 3)}</td></tr>)}</tbody></table></div>}
      {data && data.total > 0 && <Pager page={data.page} pages={data.pages} total={data.total} onPage={(page) => setQ({ ...q, page })} label="movements" />}
    </Card>
  );
}

function AdjustModal({ onClose, onDone }) {
  const prods = useLoad(() => api("/products", { params: { page_size: 200 } }), []);
  const [f, setF] = useState({ product_id: "", new_stock: "", reason: "recount", note: "" }); const [err, setErr] = useState("");
  const p = prods.data?.items.find((x) => x.id === f.product_id);
  async function save() {
    setErr(""); if (!f.product_id) return setErr("Select a product."); if (f.new_stock === "") return setErr("Enter the actual counted stock.");
    try { await api("/inventory/adjust", { method: "POST", body: { ...f, new_stock: Number(f.new_stock) } }); onDone(); } catch (e) { setErr(e.message); }
  }
  return (
    <Modal size="narrow" title="Adjust stock" onClose={onClose} footer={<><button className="btn sec" onClick={onClose}>Cancel</button><button className="btn" onClick={save}>Save adjustment</button></>}>
      <div className="col">{err && <Alert tone="bad">{err}</Alert>}
        <Field label="Product"><select className="select" value={f.product_id} onChange={(e) => setF({ ...f, product_id: e.target.value })}><option value="">Select…</option>{prods.data?.items.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>
        {p && <div className="alert">Current system stock: <b>{num(p.stock)} {unitLabel(p.unit)}</b></div>}
        <Field label={`Actual stock counted${p ? ` (${unitLabel(p.unit)})` : ""}`}><input className="input" type="number" min="0" step="any" value={f.new_stock} onChange={(e) => setF({ ...f, new_stock: e.target.value })} /></Field>
        <Field label="Reason"><select className="select" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })}><option value="recount">Physical recount</option><option value="damage">Damaged</option><option value="expired">Expired / discarded</option><option value="theft">Theft / loss</option><option value="return">Customer return</option><option value="correction">Other correction</option></select></Field>
        <Field label="Note"><input className="input" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field></div>
    </Modal>
  );
}
