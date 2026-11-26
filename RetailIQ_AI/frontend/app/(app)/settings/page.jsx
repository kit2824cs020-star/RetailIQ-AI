"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Alert, Badge, Card, Field, PageHeader, Spinner, useLoad, useToast } from "@/components/ui";
import { ftime } from "@/lib/format";

export default function Settings() {
  const { business, user, refresh } = useAuth();
  const toast = useToast();
  const owner = user.role === "owner";
  const [f, setF] = useState({ name: business.name, owner_name: business.owner_name || "", phone: business.phone || "", address: business.address || "",
    tax_rate: business.settings?.tax_rate ?? 0, gstin: business.settings?.gstin || "", receipt_footer: business.settings?.receipt_footer || "", expiry_warning_days: business.settings?.expiry_warning_days ?? 30 });
  const [err, setErr] = useState("");
  const users = useLoad(() => (owner ? api("/auth/users") : Promise.resolve([])), []);
  const audit = useLoad(() => (owner ? api("/audit", { params: { limit: 25 } }) : Promise.resolve([])), []);
  const [staff, setStaff] = useState({ name: "", email: "", password: "" });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function save() {
    setErr("");
    try { await api("/business", { method: "PATCH", body: { name: f.name, owner_name: f.owner_name, phone: f.phone, address: f.address,
      settings: { tax_rate: Number(f.tax_rate), gstin: f.gstin, receipt_footer: f.receipt_footer, expiry_warning_days: Number(f.expiry_warning_days) } } }); await refresh(); toast("Settings saved"); }
    catch (e) { setErr(e.message); }
  }
  async function addStaff() {
    try { await api("/auth/staff", { method: "POST", body: staff }); toast("Staff account created"); setStaff({ name: "", email: "", password: "" }); users.reload(); } catch (e) { toast(e.message, "bad"); }
  }
  return (
    <>
      <PageHeader title="Settings" subtitle="Store profile, billing defaults and team access." />
      <div className="grid g-side">
        <Card title="Store profile & billing defaults">
          <div className="col">{err && <Alert tone="bad">{err}</Alert>}
            <div className="form-grid">
              <Field label="Business name"><input className="input" value={f.name} onChange={set("name")} disabled={!owner} /></Field>
              <Field label="Business type"><input className="input" value={business.category_label} disabled /></Field>
              <Field label="Owner name"><input className="input" value={f.owner_name} onChange={set("owner_name")} disabled={!owner} /></Field>
              <Field label="Phone"><input className="input" value={f.phone} onChange={set("phone")} disabled={!owner} /></Field>
              <Field full label="Address"><input className="input" value={f.address} onChange={set("address")} disabled={!owner} /></Field>
              <Field label="Default tax rate % (GST)"><input className="input" type="number" min="0" max="100" value={f.tax_rate} onChange={set("tax_rate")} disabled={!owner} /></Field>
              <Field label="GSTIN (printed on receipt)"><input className="input" value={f.gstin} onChange={set("gstin")} disabled={!owner} /></Field>
              <Field label="Expiry warning window (days)"><input className="input" type="number" min="1" value={f.expiry_warning_days} onChange={set("expiry_warning_days")} disabled={!owner} /></Field>
              <Field full label="Receipt footer"><input className="input" value={f.receipt_footer} onChange={set("receipt_footer")} disabled={!owner} /></Field></div>
            {owner ? <div><button className="btn" onClick={save}>Save settings</button></div> : <Alert>Only the owner can change settings.</Alert>}</div></Card>
        {owner && <Card title="Team">
          {users.loading ? <Spinner /> : <div className="col gap-s">{users.data?.map((u) => <div key={u.id} className="row between"><div><b>{u.name}</b><div className="small muted">{u.email}</div></div><Badge tone={u.role === "owner" ? "brand" : ""}>{u.role}</Badge></div>)}</div>}
          <hr style={{ border: 0, borderTop: "1px solid var(--line)", margin: "16px 0" }} />
          <div className="col"><b>Add a staff member</b><small className="muted">Staff can bill, manage stock and purchases, but cannot delete products, void bills or change settings.</small>
            <input className="input" placeholder="Name" value={staff.name} onChange={(e) => setStaff({ ...staff, name: e.target.value })} /><input className="input" placeholder="Email" value={staff.email} onChange={(e) => setStaff({ ...staff, email: e.target.value })} />
            <input className="input" type="password" placeholder="Password (8+ chars, letters & numbers)" value={staff.password} onChange={(e) => setStaff({ ...staff, password: e.target.value })} /><button className="btn sec" onClick={addStaff}>Create staff login</button></div></Card>}
      </div>
      {owner && <Card title="Recent audit log (stock, billing & security events)" flush className="" >
        {audit.loading ? <Spinner /> : <div className="table-wrap"><table className="t"><thead><tr><th>When</th><th>Who</th><th>Action</th><th>Details</th></tr></thead><tbody>{audit.data?.map((a) => <tr key={a.id}><td className="nowrap">{ftime(a.created_at)}</td><td>{a.user_name}</td><td><Badge>{a.action}</Badge></td><td className="small muted">{JSON.stringify(a.detail)}</td></tr>)}</tbody></table></div>}</Card>}
    </>
  );
}
