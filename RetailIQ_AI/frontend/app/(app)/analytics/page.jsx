"use client";
import { useState } from "react";
import { ComposedChart, Line, Bar, BarChart, PieChart, Pie, Cell, AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend } from "recharts";
import { IndianRupee, TrendingUp, ShoppingBag, Percent, Receipt, Wallet } from "lucide-react";
import { api } from "@/lib/api";
import { Alert, Card, Empty, PageHeader, Spinner, Stat, useLoad } from "@/components/ui";
import { daysAgoIso, fdate, inr, inrC, num, todayIso, unitLabel } from "@/lib/format";

const COLORS = ["#0e9f8e", "#2563eb", "#f59e0b", "#c026d3", "#e11d48", "#16a34a", "#7c3aed", "#0891b2"];
const PRESETS = [["7 days", 6], ["30 days", 29], ["90 days", 89], ["1 year", 364]];

export default function Analytics() {
  const [r, setR] = useState({ from: daysAgoIso(29), to: todayIso(), gran: "" });
  const { data, loading, error } = useLoad(() => api("/analytics/overview", { params: { date_from: r.from, date_to: r.to, granularity: r.gran } }), [r.from, r.to, r.gran]);
  const t = data?.totals;
  return (
    <>
      <PageHeader title="Sales & purchase analytics" subtitle="Calculated live from your bills, purchases and stock ledger — no sample numbers.">
        <div className="row wrap">
          {PRESETS.map(([l, d]) => <button key={l} className={`btn sm ${r.from === daysAgoIso(d) && r.to === todayIso() ? "" : "sec"}`} onClick={() => setR({ ...r, from: daysAgoIso(d), to: todayIso() })}>{l}</button>)}
          <input className="input" type="date" style={{ width: 150 }} value={r.from} onChange={(e) => setR({ ...r, from: e.target.value })} /><input className="input" type="date" style={{ width: 150 }} value={r.to} onChange={(e) => setR({ ...r, to: e.target.value })} />
          <select className="select" style={{ width: 120 }} value={r.gran} onChange={(e) => setR({ ...r, gran: e.target.value })}><option value="">Auto</option><option value="day">Daily</option><option value="week">Weekly</option><option value="month">Monthly</option></select></div></PageHeader>
      {error && <Alert tone="bad">{error}</Alert>}
      {loading && !data ? <Spinner /> : data && <div className="col gap-l">
        <div className="grid g4">
          <Stat icon={IndianRupee} label="Total sales" value={inr(t.sales_total, 0)} sub={`${t.bills} bills · avg ${inr(t.avg_bill, 0)}`} />
          <Stat icon={ShoppingBag} tone="blue" label="Total purchases" value={inr(t.purchases, 0)} sub="stock received" />
          <Stat icon={TrendingUp} tone={t.gross_profit >= 0 ? "ok" : "bad"} label="Gross profit (estimate)" value={inr(t.gross_profit, 0)} sub={`Margin ${t.margin_pct}%`} />
          <Stat icon={Wallet} tone="warn" label="Inventory value" value={inr(data.inventory.cost_value, 0)} sub={`${num(data.inventory.units, 0)} units`} />
        </div>
        <p className="muted small" style={{ margin: 0 }}>Profit = net sales (after discounts, before tax) − cost of goods sold at the cost recorded on each bill. Range {fdate(data.range.from)} – {fdate(data.range.to)} · {data.range.granularity}ly.</p>

        <Card title="Sales vs purchases vs profit">{data.series.every((x) => !x.sales && !x.purchases) ? <Empty title="No activity in this range" /> :
          <div className="chart-box"><ResponsiveContainer><ComposedChart data={data.series}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="period" fontSize={12} tickFormatter={(x) => (x.length === 10 ? x.slice(5) : x)} /><YAxis fontSize={12} tickFormatter={inrC} width={55} /><Tooltip formatter={(v) => inr(v)} /><Legend />
            <Bar dataKey="sales" name="Sales" fill="#0e9f8e" radius={[5, 5, 0, 0]} /><Bar dataKey="purchases" name="Purchases" fill="#93c5fd" radius={[5, 5, 0, 0]} /><Line dataKey="profit" name="Gross profit" stroke="#f59e0b" strokeWidth={2.5} dot={false} /></ComposedChart></ResponsiveContainer></div>}</Card>

        <div className="grid g2">
          <Card title="Best-selling products (units)">{!data.top_products.length ? <Empty title="No sales yet" /> : <div className="chart-box"><ResponsiveContainer><BarChart data={data.top_products} layout="vertical" margin={{ left: 20 }}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis type="number" fontSize={12} /><YAxis type="category" dataKey="name" width={130} fontSize={12} /><Tooltip /><Bar dataKey="units" name="Units sold" fill="#2563eb" radius={[0, 6, 6, 0]} /></BarChart></ResponsiveContainer></div>}</Card>
          <Card title="Category-wise sales">{!data.category_sales.length ? <Empty title="No sales yet" /> : <div className="chart-box"><ResponsiveContainer><PieChart><Pie data={data.category_sales} dataKey="revenue" nameKey="category" outerRadius={105} innerRadius={55} paddingAngle={2} label={(e) => e.category}>{data.category_sales.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip formatter={(v) => inr(v)} /></PieChart></ResponsiveContainer></div>}</Card>
          <Card title="Supplier-wise purchases">{!data.supplier_purchases.length ? <Empty title="No purchases in range" /> : <div className="chart-box"><ResponsiveContainer><BarChart data={data.supplier_purchases}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="supplier" fontSize={12} /><YAxis fontSize={12} tickFormatter={inrC} width={55} /><Tooltip formatter={(v) => inr(v)} /><Bar dataKey="amount" name="Purchased" fill="#0e9f8e" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>}</Card>
          <Card title="Stock movement trend (units)">{!data.movement_trend.length ? <Empty title="No stock movement" /> : <div className="chart-box"><ResponsiveContainer><AreaChart data={data.movement_trend}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="period" fontSize={12} tickFormatter={(x) => (x.length === 10 ? x.slice(5) : x)} /><YAxis fontSize={12} width={45} /><Tooltip /><Legend /><Area dataKey="purchased" name="Received" stroke="#0e9f8e" fill="#0e9f8e33" /><Area dataKey="sold" name="Sold" stroke="#e11d48" fill="#e11d4833" /></AreaChart></ResponsiveContainer></div>}</Card>
        </div>

        <div className="grid g2">
          <Card title="Slow-moving products" flush>{!data.slow_movers.length ? <Empty title="No in-stock products" /> : <div className="table-wrap"><table className="t"><thead><tr><th>Product</th><th className="r">Sold</th><th className="r">In stock</th><th className="r">Tied-up cost</th></tr></thead><tbody>{data.slow_movers.map((p) => <tr key={p.product_id}><td><b>{p.name}</b><div className="small muted">last sold {p.last_sold ? fdate(p.last_sold) : "never in range"}</div></td><td className="r">{num(p.units_sold)} {unitLabel(p.unit)}</td><td className="r">{num(p.stock)}</td><td className="r mono">{inr(p.stock_value, 0)}</td></tr>)}</tbody></table></div>}</Card>
          <Card title="Inventory valuation by category" flush><div className="table-wrap"><table className="t"><thead><tr><th>Category</th><th className="r">Units</th><th className="r">At cost</th><th className="r">At price</th></tr></thead><tbody>{data.inventory.by_category.map((c) => <tr key={c.category}><td>{c.category}</td><td className="r">{num(c.units, 0)}</td><td className="r mono">{inr(c.cost_value, 0)}</td><td className="r mono">{inr(c.retail_value, 0)}</td></tr>)}</tbody></table></div></Card>
        </div>
      </div>}
    </>
  );
}
