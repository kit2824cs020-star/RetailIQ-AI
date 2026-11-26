"use client";
import Link from "next/link";
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { IndianRupee, TrendingUp, AlertTriangle, PackageX, Hourglass, Boxes, ShoppingCart, ClipboardList, Receipt, Flame } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Alert, Badge, Card, Empty, Spinner, Stat, useLoad } from "@/components/ui";
import { bannerUrl } from "@/lib/images";
import { fdate, ftime, inr, inrC, num, unitLabel } from "@/lib/format";

export default function Dashboard() {
  const { business } = useAuth();
  const cfg = business.config;
  const d = useLoad(() => api("/analytics/dashboard"), []);
  const r = useLoad(() => api("/recommendations"), []);
  const f = useLoad(() => api("/festivals", { params: { horizon_days: 75 } }), []);

  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  return (
    <>
      <div className="hero">
        <img src={bannerUrl(cfg)} alt="" />
        <div className="in">
          <span className="chip">{cfg.label}</span>
          <h1>{business.name}</h1>
          <p>{greet}, {business.owner_name?.split(" ")[0] || "there"}! {cfg.welcome}</p>
        </div>
      </div>

      {d.loading ? <Spinner label="Loading dashboard…" /> : d.error ? <Alert tone="bad">{d.error}</Alert> : <Body d={d.data} r={r} f={f} cfg={cfg} />}
    </>
  );
}

function Body({ d, r, f, cfg }) {
  const exp = cfg.features.expiry;
  const vsY = d.yesterday.sales > 0 ? Math.round((d.today.sales / d.yesterday.sales - 1) * 100) : null;
  const buyCount = r.data?.buy_today?.length;
  const cards = {
    sales_today: <Stat key="s" icon={IndianRupee} label="Sales today" value={inr(d.today.sales, 0)} sub={`${d.today.bills} bills${vsY !== null ? ` · ${vsY >= 0 ? "+" : ""}${vsY}% vs yesterday` : ""}`} />,
    best_sellers: <Stat key="b" icon={Flame} tone="blue" label="Best seller (14 days)" value={d.top_products[0]?.name || "—"} sub={d.top_products[0] ? `${num(d.top_products[0].units)} ${unitLabel(d.top_products[0].unit)} sold` : "No sales yet"} />,
    low_stock: <Stat key="l" icon={AlertTriangle} tone="warn" label="Low / out of stock" value={`${d.inventory.low_stock_count} / ${d.inventory.out_of_stock_count}`} sub="needs attention" />,
    expiring: exp && <Stat key="e" icon={Hourglass} tone="bad" label="Expiring soon" value={d.inventory.expiring_count} sub={`${d.inventory.expired_count} already expired`} />,
    inventory_value: <Stat key="i" icon={Boxes} tone="blue" label="Inventory value" value={inrC(d.inventory.cost_value)} sub={`${d.inventory.total_products} products`} />,
    buy_today: <Stat key="by" icon={ShoppingCart} tone="ok" label="Buy today" value={buyCount ?? "…"} sub="AI recommendations" />,
  };
  return (
    <div className="col gap-l">
      <div className="grid g4">
        {cfg.dashboard.map((k) => cards[k]).filter(Boolean)}
        <Stat icon={TrendingUp} tone="ok" label="Profit this month" value={inrC(d.month.profit)} sub={`Sales ${inrC(d.month.sales)} · Purchases ${inrC(d.month.purchases)}`} />
        <Stat icon={ClipboardList} tone="blue" label="Open purchase orders" value={d.open_purchase_orders} sub="awaiting delivery" />
      </div>

      <div className="grid g-side">
        <Card title="Sales — last 14 days" action={<Link href="/analytics" className="small">Full analytics →</Link>}>
          {d.trend.every((x) => !x.sales) ? <Empty icon={Receipt} title="No sales yet" text="Create your first bill in POS Billing and the trend appears here." action={<Link className="btn sm" href="/billing">Open POS</Link>} /> :
            <div className="chart-box sm"><ResponsiveContainer>
              <AreaChart data={d.trend}><defs><linearGradient id="gs" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0e9f8e" stopOpacity={.4} /><stop offset="1" stopColor="#0e9f8e" stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="period" tickFormatter={(x) => x.slice(5)} fontSize={12} /><YAxis fontSize={12} tickFormatter={inrC} width={55} />
                <Tooltip formatter={(v) => inr(v)} /><Area dataKey="sales" stroke="#0e9f8e" strokeWidth={2.5} fill="url(#gs)" name="Sales" /></AreaChart>
            </ResponsiveContainer></div>}
        </Card>
        <Card title="Recent bills" flush action={<Link href="/sales" className="small">All →</Link>}>
          {d.recent_bills.length === 0 ? <Empty title="No bills yet" /> :
            <table className="t"><tbody>{d.recent_bills.map((b) => (
              <tr key={b.id}><td><b>{b.bill_no}</b><div className="small muted">{ftime(b.created_at)}</div></td><td className="r bold">{inr(b.total)}{b.status === "void" && <div><Badge tone="bad">void</Badge></div>}</td></tr>))}</tbody></table>}
        </Card>
      </div>

      <div className="grid g3">
        <Card title="Stock alerts" flush>
          {d.low_stock.length === 0 ? <Empty title="All stocked up" text="Nothing is below its minimum level." /> :
            <table className="t"><tbody>{d.low_stock.map((p) => (
              <tr key={p.id}><td className="bold">{p.name}</td><td className="r">{num(p.stock)} {unitLabel(p.unit)} <Badge tone={p.stock <= 0 ? "bad" : "warn"}>{p.stock <= 0 ? "out" : `min ${num(p.min_stock)}`}</Badge></td></tr>))}</tbody></table>}
        </Card>
        {exp ? <Card title="Expiring soon" flush>
          {d.expiring_soon.length === 0 ? <Empty title="No near-expiry stock" text="Great — nothing expires in the warning window." /> :
            <table className="t"><tbody>{d.expiring_soon.map((p) => (
              <tr key={p.id}><td className="bold">{p.name}</td><td className="r">{fdate(p.expiry_date)} <Badge tone="warn">{p.days_to_expiry}d</Badge></td></tr>))}</tbody></table>}
        </Card> :
          <Card title="Top products (14 days)" flush>
            {d.top_products.length === 0 ? <Empty title="No sales yet" /> :
              <table className="t"><tbody>{d.top_products.map((p) => <tr key={p.product_id}><td className="bold">{p.name}</td><td className="r">{num(p.units)} {unitLabel(p.unit)}</td></tr>)}</tbody></table>}
          </Card>}
        <Card title="BUY TODAY" flush action={<Link href="/buy-today" className="small">All →</Link>}>
          {r.loading ? <Spinner /> : !r.data?.buy_today?.length ? <Empty title="Nothing to buy today" text="Stock + open orders cover forecast demand." /> :
            <table className="t"><tbody>{r.data.buy_today.slice(0, 6).map((p) => (
              <tr key={p.product_id}><td className="bold">{p.name}<div className="small muted">{p.supplier_name || "No supplier"}</div></td>
                <td className="r">{num(p.recommended_qty)} {unitLabel(p.unit)}<div><Badge tone={p.urgency === "critical" ? "bad" : p.urgency === "high" ? "warn" : "info"}>{p.urgency}</Badge></div></td></tr>))}</tbody></table>}
        </Card>
      </div>

      <Card title="Festival & seasonal demand signals" action={<Link href="/festivals" className="small">See all →</Link>}>
        {f.loading ? <Spinner /> : !f.data?.festivals?.length ? <Empty title="No festivals in the next 75 days" /> :
          <div className="grid g3">{f.data.festivals.slice(0, 3).map((x) => (
            <div key={x.id + x.date} className="card fest">
              <div className="img"><img src={x.image_url} alt={x.name} /><span className="tag"><Badge tone="brand">{x.type}</Badge></span><span className="days">{x.status === "in_window" ? "Happening now" : `in ${x.days_until} days`}</span></div>
              <div className="card-b col gap-s"><b>{x.name}</b><span className="small muted">{fdate(x.date)}{x.date_note ? " · approx." : ""}</span>
                <span className="small">{x.product_count ? `${x.product_count} of your products likely affected (estimate)` : "No matching products in your catalogue"}</span></div>
            </div>))}</div>}
      </Card>
    </div>
  );
}
