"use client";
import { useState } from "react";
import { Plus, Pencil, Trash2, LayoutGrid, MoveRight } from "lucide-react";
import { api } from "@/lib/api";
import { Alert, Badge, Card, Empty, Field, Modal, PageHeader, ProductThumb, Spinner, useLoad, useToast } from "@/components/ui";
import { inr, num, unitLabel } from "@/lib/format";
import { useAuth } from "@/components/AuthProvider";

export default function Shelves() {
  const { business } = useAuth();
  const toast = useToast();
  const { data, loading, reload } = useLoad(() => api("/shelves"), []);
  const [form, setForm] = useState(null); const [move, setMove] = useState(null); const [err, setErr] = useState("");
  const [target, setTarget] = useState(""); const [pos, setPos] = useState("");
  const [assignOpen, setAssignOpen] = useState(null); const [allProducts, setAll] = useState([]);

  async function save() {
    setErr("");
    try { await api(form.id ? `/shelves/${form.id}` : "/shelves", { method: form.id ? "PUT" : "POST", body: { name: form.name, location: form.location, notes: form.notes } }); toast("Shelf saved"); setForm(null); reload(); }
    catch (e) { setErr(e.message); }
  }
  async function remove(s) { if (!confirm(`Delete shelf "${s.name}"? Its products become unassigned.`)) return; try { const r = await api(`/shelves/${s.id}`, { method: "DELETE" }); toast(`Shelf deleted (${r.products_unassigned} products unassigned)`); reload(); } catch (e) { toast(e.message, "bad"); } }
  async function doMove() {
    try { await api("/shelves/assign", { method: "POST", body: { product_id: move.id, shelf_id: target || null, position: pos } }); toast("Product moved"); setMove(null); setAssignOpen(null); reload(); }
    catch (e) { toast(e.message, "bad"); }
  }
  async function openAssign(shelf) { setAll((await api("/products", { params: { page_size: 200 } })).items); setAssignOpen(shelf); }

  const shelves = data ? [...data.shelves, ...(data.unassigned.products.length ? [data.unassigned] : [])] : [];
  return (
    <>
      <PageHeader title="Shelves" subtitle="Where each product lives in your shop. Move products between shelves any time.">
        <button className="btn" onClick={() => { setErr(""); setForm({ name: "", location: "", notes: "" }); }}><Plus size={17} />Add shelf</button></PageHeader>
      {loading ? <Spinner /> : shelves.length === 0 ? <Card><Empty icon={LayoutGrid} title="No shelves yet" text="Create shelves like “Aisle 1” or “Cold rack”, then assign products to them." /></Card> :
        <div className="grid g3">{shelves.map((s) => (
          <Card key={s.id || "u"} title={<span>{s.name} {s.location && <span className="muted small">· {s.location}</span>}</span>} flush
            action={s.id ? <div className="row"><button className="icon-btn" onClick={() => { setErr(""); setForm(s); }}><Pencil size={16} /></button><button className="icon-btn" onClick={() => remove(s)}><Trash2 size={16} /></button></div> : <Badge>needs a shelf</Badge>}>
            <div className="card-b row wrap" style={{ borderBottom: "1px solid var(--line)" }}>
              <Badge tone="brand">{s.products.length} products</Badge><Badge>{num(s.total_units)} units</Badge><Badge tone="info">{inr(s.total_value, 0)}</Badge>{s.low_stock_count > 0 && <Badge tone="warn">{s.low_stock_count} low</Badge>}</div>
            <div style={{ maxHeight: 300, overflow: "auto" }}>{s.products.length === 0 ? <Empty title="Empty shelf" text="No products assigned." /> :
              s.products.map((p) => (<div key={p.id} className="pos-item" style={{ cursor: "default" }}><ProductThumb name={p.name} image={p.image_url} color={business.config.accent} />
                <div className="grow"><b>{p.name}</b><div className="small muted">{p.shelf_position || "—"}</div></div>
                <div className="right small"><b>{num(p.stock)}</b> {unitLabel(p.unit)}</div><button className="icon-btn" title="Move to another shelf" onClick={() => { setMove(p); setTarget(""); setPos(p.shelf_position || ""); }}><MoveRight size={16} /></button></div>))}</div>
            {s.id && <div className="card-b"><button className="btn sec sm block" onClick={() => openAssign(s)}><Plus size={14} />Assign product here</button></div>}
          </Card>))}</div>}

      {form && <Modal size="narrow" title={form.id ? "Edit shelf" : "Add shelf"} onClose={() => setForm(null)} footer={<><button className="btn sec" onClick={() => setForm(null)}>Cancel</button><button className="btn" onClick={save}>Save</button></>}>
        <div className="col">{err && <Alert tone="bad">{err}</Alert>}<Field label="Shelf name *"><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
          <Field label="Location"><input className="input" value={form.location || ""} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Front, left wall…" /></Field>
          <Field label="Notes"><input className="input" value={form.notes || ""} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field></div></Modal>}
      {move && <Modal size="narrow" title={`Move ${move.name}`} onClose={() => setMove(null)} footer={<><button className="btn sec" onClick={() => setMove(null)}>Cancel</button><button className="btn" onClick={doMove}>Move</button></>}>
        <div className="col"><Field label="To shelf"><select className="select" value={target} onChange={(e) => setTarget(e.target.value)}><option value="">Unassigned</option>{data.shelves.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
          <Field label="Position (row / slot)"><input className="input" value={pos} onChange={(e) => setPos(e.target.value)} placeholder="e.g. Row 2, left" /></Field></div></Modal>}
      {assignOpen && <Modal title={`Assign a product to ${assignOpen.name}`} onClose={() => setAssignOpen(null)}>
        <div className="pos-results">{allProducts.filter((p) => p.shelf_id !== assignOpen.id).map((p) => (<div key={p.id} className="pos-item" onClick={async () => { try { await api("/shelves/assign", { method: "POST", body: { product_id: p.id, shelf_id: assignOpen.id } }); toast(`${p.name} → ${assignOpen.name}`); setAssignOpen(null); reload(); } catch (e) { toast(e.message, "bad"); } }}>
          <ProductThumb name={p.name} image={p.image_url} color={business.config.accent} /><div className="grow"><b>{p.name}</b><div className="small muted">{p.shelf_name || "Unassigned"}</div></div></div>))}</div></Modal>}
    </>
  );
}
