"use client";
import { useState } from "react";
import { Plus, Trash2, Info, CalendarDays, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { Alert, Badge, Card, Empty, Field, Modal, PageHeader, Spinner, useLoad, useToast } from "@/components/ui";
import { fdate, num, unitLabel } from "@/lib/format";

export default function Festivals() {
  const toast = useToast();
  const { data, loading, error, reload } = useLoad(() => api("/festivals", { params: { horizon_days: 240 } }), []);
  const [open, setOpen] = useState(null); const [form, setForm] = useState(null); const [err, setErr] = useState("");

  async function add() {
    setErr("");
    try { await api("/festivals/custom", { method: "POST", body: form }); toast("Festival added"); setForm(null); reload(); } catch (e) { setErr(e.message); }
  }
  async function del(id) { try { await api(`/festivals/custom/${id}`, { method: "DELETE" }); toast("Removed"); reload(); } catch (e) { toast(e.message, "bad"); } }
  return (
    <>
      <PageHeader title="Festival & seasonal demand signals" subtitle="Upcoming Indian and Tamil Nadu festivals, and which of your products are likely to see higher demand.">
        <button className="btn" onClick={() => { setErr(""); setForm({ name: "", date: "", keywords: "", uplift_pct: 30, before: 3, after: 1 }); }}><Plus size={17} />Add your own event</button></PageHeader>
      {error && <Alert tone="bad">{error}</Alert>}
      {loading ? <Spinner /> : <div className="col gap-l">
        <Alert icon={<Info size={18} />}>{data.disclaimer} Lunar-calendar dates marked “approx.” can shift by a day — confirm with a panchangam.</Alert>
        {data.festivals.length === 0 ? <Card><Empty icon={Sparkles} title="No upcoming festivals" /></Card> :
          <div className="grid g3">{data.festivals.map((x) => (
            <div key={x.id + x.date} className="card fest">
              <div className="img"><img src={x.image_url} alt={x.name} /><span className="tag"><Badge tone={x.status === "in_window" ? "warn" : "brand"}>{x.status === "in_window" ? "happening now" : x.type}</Badge></span><span className="days">{x.status === "in_window" && x.days_until < 0 ? "ongoing" : x.days_until === 0 ? "Today" : `in ${x.days_until} days`}</span></div>
              <div className="card-b col gap-s grow">
                <div className="row between"><b style={{ fontSize: 16 }}>{x.name}</b>{x.custom && <button className="icon-btn" onClick={() => del(x.id)}><Trash2 size={15} /></button>}</div>
                <div className="small muted row"><CalendarDays size={14} />{fdate(x.date)} · demand window {fdate(x.window_start)} – {fdate(x.window_end)}{x.date_note && <Badge tone="warn">approx.</Badge>}</div>
                <p className="small" style={{ margin: 0 }}>{x.description}</p>
                {x.products.length ? <>
                  <div className="small bold">Your products likely affected (estimate)</div>
                  {x.products.slice(0, 3).map((p) => <div key={p.product_id} className="row between small"><span>{p.name}</span><span><b>+{p.uplift_pct}%</b> <Badge tone={p.uplift_source === "observed" ? "ok" : ""}>{p.uplift_source === "observed" ? "measured" : "assumed"}</Badge></span></div>)}
                  <button className="btn sec sm" onClick={() => setOpen(x)}>All {x.product_count} products &amp; purchase estimate</button></> :
                  <div className="small muted">None of your current products match this event.</div>}
              </div></div>))}</div>}
      </div>}

      {open && <Modal size="wide" title={`${open.name} — ${fdate(open.date)}`} onClose={() => setOpen(null)}>
        <div className="col"><Alert icon={<Info size={18} />}>“Baseline/day” is your <b>actual</b> recent average sales. “Expected uplift” and extra units are <b>estimates</b>. “measured” = calculated from your own sales around this festival in earlier years; “assumed” = planning assumption, not measured. Products with no recent sales get no quantity estimate.</Alert>
          <div className="table-wrap"><table className="t"><thead><tr><th>Product</th><th className="r">Stock</th><th className="r">Baseline / day (actual)</th><th className="r">Expected uplift</th><th className="r">Est. demand in window</th><th className="r">Suggested extra purchase</th></tr></thead>
            <tbody>{open.products.map((p) => <tr key={p.product_id}><td><b>{p.name}</b></td><td className="r">{num(p.stock)} {unitLabel(p.unit)}</td><td className="r mono">{p.has_sales_history ? num(p.baseline_daily) : "no sales"}</td>
              <td className="r">+{p.uplift_pct}% <Badge tone={p.uplift_source === "observed" ? "ok" : ""}>{p.uplift_source === "observed" ? `measured (${p.observations}×)` : "assumed"}</Badge></td><td className="r mono">{p.has_sales_history ? `${num(p.est_window_demand)} ${unitLabel(p.unit)}` : "—"}</td><td className="r bold mono">{p.suggested_extra_units ? `${num(p.suggested_extra_units)} ${unitLabel(p.unit)}` : "—"}</td></tr>)}</tbody></table></div></div></Modal>}

      {form && <Modal size="narrow" title="Add your own event" onClose={() => setForm(null)} footer={<><button className="btn sec" onClick={() => setForm(null)}>Cancel</button><button className="btn" onClick={add}>Add</button></>}>
        <div className="col">{err && <Alert tone="bad">{err}</Alert>}
          <Field label="Name *"><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Temple festival" /></Field>
          <Field label="Date *"><input className="input" type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></Field>
          <Field label="Product keywords *" hint="Comma separated — products whose name/category contains these are affected"><input className="input" value={form.keywords} onChange={(e) => setForm({ ...form, keywords: e.target.value })} placeholder="sweet, sugar, ghee" /></Field>
          <div className="form-grid"><Field label="Expected uplift %"><input className="input" type="number" value={form.uplift_pct} onChange={(e) => setForm({ ...form, uplift_pct: e.target.value })} /></Field>
            <Field label="Ramp-up days before"><input className="input" type="number" min="0" value={form.before} onChange={(e) => setForm({ ...form, before: e.target.value })} /></Field></div></div></Modal>}
    </>
  );
}
