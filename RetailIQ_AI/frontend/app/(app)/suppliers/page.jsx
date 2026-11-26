"use client";
import { useState } from "react";
import { Plus, Pencil, Trash2, Truck } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Alert, Card, Empty, Field, Modal, PageHeader, Spinner, useLoad, useToast } from "@/components/ui";
import { inr } from "@/lib/format";

export default function Suppliers() {
  const { user } = useAuth();
  const toast = useToast();
  const { data, loading, reload } = useLoad(() => api("/suppliers"), []);
  const [form, setForm] = useState(null); const [err, setErr] = useState("");
  async function save() {
    setErr("");
    try { await api(form.id ? `/suppliers/${form.id}` : "/suppliers", { method: form.id ? "PUT" : "POST", body: { ...form, lead_time_days: Number(form.lead_time_days || 2) } }); toast("Supplier saved"); setForm(null); reload(); }
    catch (e) { setErr(e.message); }
  }
  const remove = async (s) => { if (!confirm(`Delete ${s.name}?`)) return; try { await api(`/suppliers/${s.id}`, { method: "DELETE" }); toast("Supplier deleted"); reload(); } catch (e) { toast(e.message, "bad"); } };
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  return (
    <>
      <PageHeader title="Suppliers" subtitle="Who you buy from, their lead times and purchase history."><button className="btn" onClick={() => { setErr(""); setForm({ name: "", phone: "", email: "", address: "", gstin: "", lead_time_days: 2, notes: "" }); }}><Plus size={17} />Add supplier</button></PageHeader>
      <Card flush>{loading ? <Spinner /> : !data?.length ? <Empty icon={Truck} title="No suppliers yet" text="Add suppliers so purchases and BUY TODAY lead times are accurate." /> :
        <div className="table-wrap"><table className="t"><thead><tr><th>Supplier</th><th>Contact</th><th>Lead time</th><th className="r">Products</th><th className="r">Purchases</th><th className="r">Total purchased</th><th /></tr></thead>
          <tbody>{data.map((s) => (<tr key={s.id}><td><b>{s.name}</b><div className="small muted">{s.address}</div></td><td>{s.phone}<div className="small muted">{s.email}</div></td><td>{s.lead_time_days} days</td>
            <td className="r">{s.product_count}</td><td className="r">{s.purchase_count}</td><td className="r mono bold">{inr(s.total_purchased)}</td>
            <td className="r nowrap"><button className="icon-btn" onClick={() => { setErr(""); setForm(s); }}><Pencil size={16} /></button>{user.role === "owner" && <button className="icon-btn" onClick={() => remove(s)}><Trash2 size={16} /></button>}</td></tr>))}</tbody></table></div>}</Card>
      {form && <Modal title={form.id ? "Edit supplier" : "Add supplier"} onClose={() => setForm(null)} footer={<><button className="btn sec" onClick={() => setForm(null)}>Cancel</button><button className="btn" onClick={save}>Save supplier</button></>}>
        <div className="col">{err && <Alert tone="bad">{err}</Alert>}<div className="form-grid">
          <Field full label="Name *"><input className="input" value={form.name} onChange={set("name")} /></Field><Field label="Phone"><input className="input" value={form.phone || ""} onChange={set("phone")} /></Field>
          <Field label="Email"><input className="input" value={form.email || ""} onChange={set("email")} /></Field><Field label="Lead time (days)"><input className="input" type="number" min="0" value={form.lead_time_days} onChange={set("lead_time_days")} /></Field>
          <Field label="GSTIN"><input className="input" value={form.gstin || ""} onChange={set("gstin")} /></Field><Field full label="Address"><input className="input" value={form.address || ""} onChange={set("address")} /></Field></div></div></Modal>}
    </>
  );
}
