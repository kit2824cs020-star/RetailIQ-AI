"use client";
import { useCallback, useEffect, useState } from "react";
import { Eye, Ban } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import ReceiptModal from "@/components/Receipt";
import { Alert, Badge, Card, Empty, Modal, PageHeader, Pager, SearchBox, Spinner, useToast } from "@/components/ui";
import { daysAgoIso, fdate, ftime, inr, todayIso } from "@/lib/format";

export default function Sales() {
  const { user, business } = useAuth();
  const toast = useToast();
  const [q, setQ] = useState({ search: "", date_from: daysAgoIso(30), date_to: todayIso(), status: "", page: 1 });
  const [list, setList] = useState(null); const [err, setErr] = useState("");
  const [view, setView] = useState(null); const [voidB, setVoidB] = useState(null); const [reason, setReason] = useState("");

  const load = useCallback(() => api("/billing", { params: { ...q, page_size: 15 } }).then((r) => { setList(r); setErr(""); }).catch((e) => setErr(e.message)), [q]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);
  const open = async (id) => setView(await api(`/billing/${id}`));
  async function doVoid() {
    try { await api(`/billing/${voidB.id}/void`, { method: "POST", body: { reason } }); toast("Bill voided and stock restored"); setVoidB(null); setReason(""); load(); }
    catch (e) { toast(e.message, "bad"); }
  }
  return (
    <>
      <PageHeader title="Sales history" subtitle="Every bill you have created. Void a bill to restore its stock." />
      <Card flush>
        <div className="card-b row wrap" style={{ borderBottom: "1px solid var(--line)" }}>
          <div className="grow" style={{ minWidth: 200 }}><SearchBox value={q.search} onChange={(v) => setQ({ ...q, search: v, page: 1 })} placeholder="Bill number or customer…" /></div>
          <input className="input" type="date" style={{ width: 160 }} value={q.date_from} onChange={(e) => setQ({ ...q, date_from: e.target.value, page: 1 })} />
          <input className="input" type="date" style={{ width: 160 }} value={q.date_to} onChange={(e) => setQ({ ...q, date_to: e.target.value, page: 1 })} />
          <select className="select" style={{ width: 140 }} value={q.status} onChange={(e) => setQ({ ...q, status: e.target.value, page: 1 })}><option value="">All</option><option value="completed">Completed</option><option value="void">Void</option></select>
        </div>
        {err && <div className="card-b"><Alert tone="bad">{err}</Alert></div>}
        {!list ? <Spinner /> : list.total === 0 ? <Empty title="No bills in this range" text="Change the dates or create a bill in POS Billing." /> :
          <div className="table-wrap"><table className="t"><thead><tr><th>Bill</th><th>Date</th><th>Customer</th><th>Items</th><th>Payment</th><th className="r">Total</th><th>Status</th><th /></tr></thead>
            <tbody>{list.items.map((b) => (
              <tr key={b.id}><td><b>{b.bill_no}</b>{b.source === "scan" && <> <Badge tone="info">scanned</Badge></>}</td><td>{ftime(b.created_at)}</td><td>{b.customer_name || "—"}</td><td>{b.item_count}</td><td>{b.payment_method}</td>
                <td className="r mono bold">{inr(b.total)}</td><td>{b.status === "void" ? <Badge tone="bad">void</Badge> : <Badge tone="ok">paid</Badge>}</td>
                <td className="r nowrap"><button className="btn sec sm" onClick={() => open(b.id)}><Eye size={14} />Receipt</button>{user.role === "owner" && b.status !== "void" && <> <button className="icon-btn" title="Void bill" onClick={() => setVoidB(b)}><Ban size={16} /></button></>}</td></tr>))}</tbody></table></div>}
        {list && list.total > 0 && <div className="pager"><span>Completed total in range: <b>{inr(list.sum_total)}</b></span></div>}
        {list && list.total > 0 && <Pager page={list.page} pages={list.pages} total={list.total} onPage={(page) => setQ({ ...q, page })} label="bills" />}
      </Card>
      {view && <ReceiptModal bill={view} business={business} onClose={() => setView(null)} />}
      {voidB && <Modal size="narrow" title={`Void ${voidB.bill_no}?`} onClose={() => setVoidB(null)} footer={<><button className="btn sec" onClick={() => setVoidB(null)}>Cancel</button><button className="btn danger" onClick={doVoid}>Void bill</button></>}>
        <p>All items return to stock and the bill is excluded from analytics.</p><input className="input" placeholder="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value)} /></Modal>}
    </>
  );
}
