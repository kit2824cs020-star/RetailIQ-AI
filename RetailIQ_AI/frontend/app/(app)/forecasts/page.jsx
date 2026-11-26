"use client";
import { useEffect, useState } from "react";
import { ComposedChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend, ReferenceLine, LineChart } from "recharts";
import { BrainCircuit, Play, FlaskConical, ShieldAlert, Info } from "lucide-react";
import { api } from "@/lib/api";
import { Alert, Badge, Card, Empty, PageHeader, Spinner, Tabs, useToast } from "@/components/ui";
import { fdate, ftime, num, unitLabel } from "@/lib/format";

const MODEL_COLORS = { baseline: "#94a3b8", xgboost: "#f59e0b", lstm: "#c026d3", tft: "#0e9f8e", actual: "#10303a" };

export default function Forecasts() {
  const toast = useToast();
  const [tab, setTab] = useState("forecast");
  const [pid, setPid] = useState("");
  const [data, setData] = useState(null); const [err, setErr] = useState("");
  const [risks, setRisks] = useState(null);
  const [busy, setBusy] = useState("");

  const load = (p = pid) => api("/forecasts", { params: { product_id: p } }).then((d) => { setData(d); setErr(""); if (!p && d.forecast?.items?.length) setPid(d.forecast.items[0].product_id); }).catch((e) => setErr(e.message));
  useEffect(() => { load(""); api("/recommendations").then(setRisks).catch(() => {}); }, []);
  useEffect(() => { if (pid) load(pid); }, [pid]);

  async function run(kind) {
    setBusy(kind);
    try {
      if (kind === "forecast") { await api("/forecasts/run", { method: "POST", body: { use_ai: true } }); toast("Forecast generated"); }
      else { const r = await api("/forecasts/evaluate", { method: "POST", body: {} }); toast(r.status === "ok" ? `Evaluation done — best: ${r.best_label}` : r.message, r.status === "ok" ? "ok" : "bad"); }
      await load(pid); api("/recommendations").then(setRisks);
    } catch (e) { toast(e.message, "bad"); } finally { setBusy(""); }
  }
  const f = data?.forecast; const sel = f?.selected; const ev = data?.evaluation;
  const chart = sel ? [...sel.history.map((h) => ({ date: h.date, actual: h.qty })), ...sel.daily.map((d) => ({ date: d.date, forecast: d.qty, low: d.low, high: d.high }))] : [];
  const item = f?.items?.find((i) => i.product_id === pid);

  return (
    <>
      <PageHeader title="DNN demand forecasts" subtitle="30-day, product-wise demand forecasts from historical sales, weekends, seasons and festivals.">
        <button className="btn sec" onClick={() => run("evaluate")} disabled={!!busy}><FlaskConical size={17} />{busy === "evaluate" ? "Evaluating… (can take minutes)" : "Run model comparison"}</button>
        <button className="btn" onClick={() => run("forecast")} disabled={!!busy}><Play size={17} />{busy === "forecast" ? "Generating…" : "Generate forecast"}</button></PageHeader>
      {err && <Alert tone="bad">{err}</Alert>}
      {!data ? <Spinner /> : <div className="col gap-l">
        <div style={{ display: "flex" }}><Tabs value={tab} onChange={setTab} items={[{ value: "forecast", label: "Product forecasts" }, { value: "risk", label: "Stock-out risk" }, { value: "models", label: "Model comparison" }]} /></div>

        {!f ? <Card><Empty icon={BrainCircuit} title="No forecast yet" text="Record some sales (the seed script can create demo history), then press “Generate forecast”. Products need at least 14 days of sales history." /></Card> : <>
          {tab === "forecast" && <>
            <Alert tone={f.model === "statistical-fallback" ? "warn" : "ok"} icon={<Info size={18} />}>
              Generated {ftime(f.generated_at)} using <b>{f.model}</b> (history through {fdate(f.as_of)}). {f.model_note}
              {f.ai_error && <><br />AI service note: {f.ai_error}</>} <br /><span className="small">Forecast values are <b>estimates</b>; “actual” lines are real recorded sales.</span></Alert>
            <Card title={<div className="row"><select className="select" style={{ width: 280 }} value={pid} onChange={(e) => setPid(e.target.value)}>{f.items.map((i) => <option key={i.product_id} value={i.product_id}>{i.name}</option>)}</select></div>}
              action={item && <div className="row wrap"><Badge tone="brand">{item.method}</Badge>{item.festival_layer_applied && <Badge tone="warn">festival adjustment</Badge>}</div>}>
              {!sel ? <Spinner /> : <>
                <div className="chart-box"><ResponsiveContainer><ComposedChart data={chart}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="date" fontSize={12} tickFormatter={(x) => x.slice(5)} minTickGap={28} /><YAxis fontSize={12} width={45} /><Tooltip formatter={(v) => (v == null ? "—" : num(v))} /><Legend />
                  <ReferenceLine x={sel.daily[0].date} stroke="#94a3b8" strokeDasharray="4 4" label={{ value: "today", fontSize: 11 }} />
                  <Line dataKey="actual" name="Actual sales" stroke="#10303a" strokeWidth={2} dot={false} connectNulls={false} />
                  <Line dataKey="forecast" name="Forecast (estimate)" stroke="#0e9f8e" strokeWidth={2.5} dot={false} />
                  <Line dataKey="high" name="Upper (P90)" stroke="#9fdcd4" strokeDasharray="5 4" dot={false} /><Line dataKey="low" name="Lower (P10)" stroke="#9fdcd4" strokeDasharray="5 4" dot={false} /></ComposedChart></ResponsiveContainer></div>
                <div className="grid g4" style={{ marginTop: 14 }}>
                  <Mini l="Next 7 days" v={`${num(sel.daily.slice(0, 7).reduce((s, d) => s + d.qty, 0))} ${unitLabel(sel.unit)}`} /><Mini l="Next 30 days" v={`${num(sel.total_30d)} ${unitLabel(sel.unit)}`} />
                  <Mini l="Forecast avg / day" v={num(sel.avg_daily)} /><Mini l="Recent actual avg / day" v={num(sel.recent_avg_daily)} /></div>
                {Object.keys(sel.festival_adjustments || {}).length > 0 && <Alert tone="warn" icon={<Info size={18} />}>Festival layer applied: {Object.entries(sel.festival_adjustments).map(([n, v]) => `${n} (+${v.uplift_pct}%, ${v.source === "observed" ? "measured from your past sales" : "planning assumption"})`).join("; ")}.</Alert>}</>}
            </Card>
            <Card title="All products — 30-day outlook" flush><div className="table-wrap"><table className="t"><thead><tr><th>Product</th><th className="r">Next 30 days</th><th className="r">Avg/day (forecast)</th><th className="r">Avg/day (recent actual)</th><th>Method</th></tr></thead>
              <tbody>{f.items.map((i) => <tr key={i.product_id} style={{ cursor: "pointer" }} onClick={() => setPid(i.product_id)}><td><b>{i.name}</b></td><td className="r mono bold">{num(i.total_30d)} {unitLabel(i.unit)}</td><td className="r mono">{num(i.avg_daily)}</td><td className="r mono">{num(i.recent_avg_daily)}</td><td><Badge>{i.method}</Badge>{i.festival_layer_applied && <> <Badge tone="warn">festival</Badge></>}</td></tr>)}</tbody></table></div></Card></>}

          {tab === "risk" && <Card title="Products likely to run out (next 30 days)" flush action={<Badge tone="warn"><ShieldAlert size={13} />early warning</Badge>}>
            {!risks?.stockout_risks?.length ? <Empty title="No stock-out risk detected" text="Current stock covers forecast demand for the next 30 days." /> :
              <div className="table-wrap"><table className="t"><thead><tr><th>Product</th><th className="r">Stock</th><th className="r">Days left</th><th>Estimated stock-out</th><th>Risk</th><th className="r">On order</th></tr></thead>
                <tbody>{risks.stockout_risks.map((r) => <tr key={r.product_id}><td><b>{r.name}</b><div className="small muted">lead time {r.lead_time_days}d · {r.supplier_name || "no supplier"}</div></td><td className="r">{num(r.stock)} {unitLabel(r.unit)}</td><td className="r mono">{r.days_to_stockout ?? "—"}</td><td>{r.stockout_date ? fdate(r.stockout_date) : "—"}</td>
                  <td><Badge tone={r.risk === "critical" ? "bad" : r.risk === "high" ? "warn" : r.risk === "medium" ? "info" : ""}>{r.risk}</Badge></td><td className="r">{num(r.incoming)}</td></tr>)}</tbody></table></div>}</Card>}
        </>}

        {tab === "models" && <Models ev={ev} />}
      </div>}
    </>
  );
}
const Mini = ({ l, v }) => <div className="card card-b" style={{ boxShadow: "none" }}><div className="small muted">{l}</div><div className="bold" style={{ fontSize: 18 }}>{v}</div></div>;

function Models({ ev }) {
  if (!ev) return <Card><Empty icon={FlaskConical} title="No model comparison yet" text="Press “Run model comparison”. The AI service trains Baseline, XGBoost, LSTM and a Temporal Fusion Transformer on a time-based train / validation / test split and reports real MAE, RMSE and MAPE." /></Card>;
  if (ev.status !== "ok") return <Alert tone="warn">{ev.message}</Alert>;
  const ok = ev.models.filter((m) => m.available);
  const bars = ok.map((m) => ({ model: m.label.replace("Temporal Fusion Transformer", "TFT").replace(" (weekday seasonal-naive)", ""), MAE: m.test.mae, RMSE: m.test.rmse, MAPE: m.test.mape }));
  const ts = ev.test_series.dates.map((d, i) => ({ date: d, actual: ev.test_series.actual[i], ...Object.fromEntries(ok.map((m) => [m.model, ev.test_series[m.model]?.[i]])) }));
  return (
    <div className="col gap-l">
      <Alert tone="ok"><b>Best model: {ev.best_label}</b> (selected on {ev.selection_metric}). {ev.explanation}</Alert>
      <Card title="Evaluation results (test window)" flush action={<span className="small muted">evaluated {ftime(ev.created_at)}</span>}>
        <div className="table-wrap"><table className="t"><thead><tr><th>Model</th><th className="r">MAE</th><th className="r">RMSE</th><th className="r">MAPE %</th><th className="r">Validation RMSE</th><th className="r">Train time</th><th>Status</th></tr></thead>
          <tbody>{ev.models.map((m) => m.available ? <tr key={m.model}><td><b>{m.label}</b>{m.model === ev.best_model && <> <Badge tone="ok">best</Badge></>}</td><td className="r mono">{m.test.mae}</td><td className="r mono">{m.test.rmse}</td><td className="r mono">{m.test.mape ?? "—"}</td><td className="r mono">{m.validation.rmse}</td><td className="r">{m.train_seconds}s</td><td><Badge tone="ok">evaluated</Badge></td></tr>
            : <tr key={m.model}><td><b>{m.label}</b></td><td colSpan={5} className="muted small">{m.reason}</td><td><Badge tone="bad">not run</Badge></td></tr>)}</tbody></table></div>
        <div className="card-b small muted">{ev.mape_note} Split (chronological, no shuffling): train {ev.split.train_range[0]} → {ev.split.train_range[1]} ({ev.split.train_days} d) · validation {ev.split.validation_range[0]} → {ev.split.validation_range[1]} · test {ev.split.test_range[0]} → {ev.split.test_range[1]} · {ev.split.products} products.</div></Card>
      <div className="grid g2">
        <Card title="Error comparison (lower is better)"><div className="chart-box sm"><ResponsiveContainer><BarChart data={bars}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="model" fontSize={12} /><YAxis fontSize={12} width={40} /><Tooltip /><Legend /><Bar dataKey="MAE" fill="#0e9f8e" radius={[5, 5, 0, 0]} /><Bar dataKey="RMSE" fill="#2563eb" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div></Card>
        <Card title="Test window: actual vs predicted (all products, units/day)"><div className="chart-box sm"><ResponsiveContainer><LineChart data={ts}><CartesianGrid strokeDasharray="3 3" stroke="#e3eeee" /><XAxis dataKey="date" fontSize={12} tickFormatter={(x) => x.slice(5)} /><YAxis fontSize={12} width={45} /><Tooltip /><Legend />
          <Line dataKey="actual" name="Actual" stroke={MODEL_COLORS.actual} strokeWidth={2.5} dot={false} />{ok.map((m) => <Line key={m.model} dataKey={m.model} name={m.label.split(" ")[0]} stroke={MODEL_COLORS[m.model]} dot={false} strokeWidth={1.8} />)}</LineChart></ResponsiveContainer></div></Card>
      </div>
    </div>
  );
}
