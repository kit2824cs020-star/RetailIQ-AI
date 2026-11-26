"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { ShoppingCart, PackageCheck, RefreshCw, Info } from "lucide-react";
import { api } from "@/lib/api";
import { Alert, Badge, Card, Empty, PageHeader, Spinner, Stat, useLoad, useToast } from "@/components/ui";
import { fdate, inr, num, unitLabel } from "@/lib/format";

export default function BuyToday() {
  const toast = useToast();
  const { data, loading, error, reload } = useLoad(() => api("/recommendations"), []);
  const [sel, setSel] = useState({});
  const [busy, setBusy] = useState(false);
  const rows = data?.buy_today || [];
  const chosen = rows.filter((r) => sel[r.product_id] !== false);

  async function placeOrders() {
    setBusy(true);
    try {
      const bySupplier = {};
      chosen.forEach((r) => { (bySupplier[r.supplier_id || ""] ||= []).push(r); });
      for (const [sid, items] of Object.entries(bySupplier)) {
        await api("/purchases", { method: "POST", body: { status: "ordered", supplier_id: sid || undefined, notes: "Created from BUY TODAY recommendations",
          items: items.map((r) => ({ product_id: r.product_id, quantity: r.recommended_qty, unit: r.unit, unit_cost: r.cost_price || 0 })) } });
      }
      toast(`${Object.keys(bySupplier).length} purchase order(s) created`); reload();
    } catch (e) { toast(e.message, "bad"); } finally { setBusy(false); }
  }
  return (
    <>
      <PageHeader title="BUY TODAY" subtitle="What to reorder right now — from forecast demand, current stock, supplier lead time, safety stock, open orders and near-expiry stock.">
        <button className="btn sec" onClick={reload}><RefreshCw size={16} />Refresh</button>
        <button className="btn" disabled={!chosen.length || busy} onClick={placeOrders}><PackageCheck size={17} />{busy ? "Creating…" : `Create purchase order${chosen.length ? ` (${chosen.length})` : ""}`}</button></PageHeader>
      {error && <Alert tone="bad">{error}</Alert>}
      {loading && !data ? <Spinner label="Calculating recommendations…" /> : data && <div className="col gap-l">
        <div className="grid g3">
          <Stat icon={ShoppingCart} tone="ok" label="Products to buy today" value={rows.length} sub={`${data.sufficient_count} products have sufficient stock`} />
          <Stat icon={Info} tone="blue" label="Estimated cost" value={inr(data.est_total_cost, 0)} sub="at current cost prices" />
          <Stat icon={Info} tone="warn" label="Forecast used" value={data.forecast?.model || "none"} sub={data.forecast ? `history through ${fdate(data.forecast.as_of)}` : "record sales to enable"} /></div>
        <Alert icon={<Info size={18} />}>{data.assumptions.rule} Safety stock uses a 95% service level (z = {data.assumptions.service_level_z}). Quantities already on open purchase orders are subtracted, and stock that will expire before it can be sold is not counted as usable.</Alert>
        <Card flush>{rows.length === 0 ? <Empty icon={PackageCheck} title="Nothing to buy today" text="Current stock plus open orders cover forecast demand over the lead time. No unnecessary purchases recommended." /> :
          <div className="table-wrap"><table className="t"><thead><tr><th /><th>Product</th><th>Urgency</th><th className="r">Stock</th><th className="r">On order</th><th>Stock-out</th><th className="r">Buy</th><th className="r">Est. cost</th><th>Why</th></tr></thead>
            <tbody>{rows.map((r) => <tr key={r.product_id}><td><input type="checkbox" checked={sel[r.product_id] !== false} onChange={(e) => setSel({ ...sel, [r.product_id]: e.target.checked })} /></td>
              <td><b>{r.name}</b><div className="small muted">{r.supplier_name || "No supplier"} · lead {r.lead_time_days}d</div></td>
              <td><Badge tone={r.urgency === "critical" ? "bad" : r.urgency === "high" ? "warn" : "info"}>{r.urgency}</Badge>{r.basis === "min_stock_rule" && <div className="small muted">min-stock rule</div>}</td>
              <td className="r">{num(r.stock)} {unitLabel(r.unit)}</td><td className="r">{num(r.incoming)}</td><td>{r.stockout_date ? <>{fdate(r.stockout_date)}<div className="small muted">in {r.days_to_stockout} d</div></> : "—"}</td>
              <td className="r bold mono" style={{ color: "var(--brand-d)" }}>{num(r.recommended_qty)} {unitLabel(r.unit)}</td><td className="r mono">{inr(r.est_cost, 0)}</td><td className="small" style={{ maxWidth: 320 }}>{r.reason}</td></tr>)}</tbody></table></div>}</Card>
      </div>}
    </>
  );
}
