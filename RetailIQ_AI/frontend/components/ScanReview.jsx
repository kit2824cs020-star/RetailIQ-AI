"use client";
import { useRef, useState } from "react";
import { Camera, Upload, Trash2, ScanLine } from "lucide-react";
import { api } from "@/lib/api";
import { Alert, Badge, Modal, Spinner } from "@/components/ui";
import { entryUnits, unitLabel } from "@/lib/format";

/** Upload a handwritten note / invoice -> OCR/AI -> human verification table -> onUse(rows, meta).
 *  Nothing touches stock here; the caller still requires an explicit Confirm. */
export default function ScanReview({ kind, products, onClose, onUse }) {
  const file = useRef(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [res, setRes] = useState(null);
  const [rows, setRows] = useState([]);
  const byId = Object.fromEntries(products.map((p) => [p.id, p]));

  async function upload(f) {
    if (!f) return;
    setBusy(true); setErr(""); setRes(null);
    try {
      const form = new FormData(); form.append("file", f);
      const r = await api(kind === "sale" ? "/scan/sales" : "/scan/purchases", { method: "POST", form });
      setRes(r);
      setRows(r.items.map((i, k) => ({ key: k, raw: i.raw_text || i.name, name: i.name, product_id: i.product_id || "", quantity: i.quantity, unit: i.unit || byId[i.product_id]?.unit || "",
        price: i.price ?? "", status: i.match_status })));
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  const upd = (k, patch) => setRows((rs) => rs.map((r) => (r.key === k ? { ...r, ...patch } : r)));
  const valid = rows.filter((r) => r.product_id && Number(r.quantity) > 0);
  const unmatched = rows.filter((r) => !r.product_id).length;

  return (
    <Modal size="wide" title={kind === "sale" ? "Scan handwritten / printed bill" : "Scan supplier invoice or purchase note"} onClose={onClose}
      footer={res && <><span className="muted small grow">{valid.length} line(s) ready{unmatched ? ` · ${unmatched} unmatched will be skipped` : ""}</span>
        <button className="btn sec" onClick={() => { setRes(null); setRows([]); }}>Scan another</button>
        <button className="btn" disabled={!valid.length} onClick={() => onUse(valid, res)}>Use {valid.length} verified line(s)</button></>}>
      <div className="col gap-l">
        <Alert>Photos are read by {res?.provider?.startsWith("gemini") ? "Gemini Vision" : "AI/OCR"}. <b>Review every line</b> — stock changes only after you confirm the {kind === "sale" ? "bill" : "purchase"}.</Alert>
        {err && <Alert tone="bad">{err}</Alert>}
        {busy && <Spinner label="Reading document…" />}
        {!res && !busy && (
          <div className="empty" style={{ border: "2px dashed var(--line)", borderRadius: 16 }}>
            <div className="ic"><ScanLine size={26} /></div><h4>Upload a photo or PDF</h4>
            <div>JPG, PNG, WEBP or PDF · clear, well-lit and flat works best</div>
            <input ref={file} type="file" accept="image/*,application/pdf" capture="environment" hidden onChange={(e) => upload(e.target.files?.[0])} />
            <div className="row" style={{ justifyContent: "center", marginTop: 14 }}>
              <button className="btn" onClick={() => file.current.click()}><Camera size={16} />Take / choose photo</button>
            </div>
          </div>)}
        {res && <>
          {res.warnings?.map((w, i) => <Alert key={i} tone="warn">{w}</Alert>)}
          <div className="row wrap small muted">
            {res.invoice_no && <Badge>Invoice {res.invoice_no}</Badge>}{res.supplier_name && <Badge>{res.supplier_name}</Badge>}{res.date && <Badge>{res.date}</Badge>}<Badge tone="info">{res.provider}</Badge>
          </div>
          {rows.length === 0 ? <Alert tone="warn">No items were detected. Try a clearer photo or enter items manually.</Alert> :
            <div className="table-wrap"><table className="t">
              <thead><tr><th>Read as</th><th>Matched product</th><th style={{ width: 90 }}>Qty</th><th style={{ width: 100 }}>Unit</th>{<th style={{ width: 110 }}>{kind === "sale" ? "Price ₹" : "Cost ₹"}</th>}<th /></tr></thead>
              <tbody>{rows.map((r) => {
                const p = byId[r.product_id];
                return (<tr key={r.key}>
                  <td><div>{r.raw}</div><Badge tone={r.status === "matched" ? "ok" : r.status === "review" ? "warn" : "bad"}>{r.status}</Badge></td>
                  <td><select className="select" value={r.product_id} onChange={(e) => { const pr = byId[e.target.value]; upd(r.key, { product_id: e.target.value, unit: pr?.unit || r.unit, status: "matched" }); }}>
                    <option value="">— not matched (skip) —</option>{products.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></td>
                  <td><input className="input" type="number" min="0" step="any" value={r.quantity} onChange={(e) => upd(r.key, { quantity: e.target.value })} /></td>
                  <td><select className="select" value={r.unit} onChange={(e) => upd(r.key, { unit: e.target.value })}>{(p ? entryUnits(p.unit) : [r.unit || "pcs"]).map((u) => <option key={u} value={u}>{unitLabel(u)}</option>)}</select></td>
                  <td><input className="input" type="number" min="0" step="any" value={r.price} placeholder={kind === "sale" && p ? p.selling_price : ""} onChange={(e) => upd(r.key, { price: e.target.value })} /></td>
                  <td><button className="icon-btn" onClick={() => setRows(rows.filter((x) => x.key !== r.key))}><Trash2 size={16} /></button></td></tr>);
              })}</tbody></table></div>}
        </>}
      </div>
    </Modal>
  );
}
