"use client";
import { useCallback, useEffect, useState } from "react";
import { Plus, Pencil, Trash2, Copy, Package, ArrowUpDown } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import ProductForm from "@/components/ProductForm";
import { Alert, Badge, Card, Empty, FlagBadges, Modal, PageHeader, Pager, ProductThumb, SearchBox, Spinner, useLoad, useToast } from "@/components/ui";
import { fdate, inr, num, unitLabel } from "@/lib/format";

export default function Products() {
  const { user, business } = useAuth();
  const cfg = business.config;
  const toast = useToast();
  const meta = useLoad(() => api("/products/meta"), []);
  const [q, setQ] = useState({ search: "", category: "", status: "", sort: "name", order: "asc", page: 1 });
  const [list, setList] = useState(null); const [err, setErr] = useState(""); const [busy, setBusy] = useState(true);
  const [form, setForm] = useState(null); const [del, setDel] = useState(null);

  const load = useCallback(async () => {
    setBusy(true);
    try { setList(await api("/products", { params: { ...q, page_size: 15 } })); setErr(""); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  }, [q]);
  useEffect(() => { const t = setTimeout(load, q.search ? 250 : 0); return () => clearTimeout(t); }, [load, q.search]);

  const sortBy = (col) => setQ((s) => ({ ...s, sort: col, order: s.sort === col && s.order === "asc" ? "desc" : "asc", page: 1 }));
  const Th = ({ col, children, cls = "" }) => <th className={`sortable ${cls}`} onClick={() => sortBy(col)}>{children} <ArrowUpDown size={11} style={{ verticalAlign: "middle", opacity: q.sort === col ? 1 : .35 }} /></th>;

  async function remove() {
    try { const r = await api(`/products/${del.id}`, { method: "DELETE" }); toast(r.archived ? r.message : "Product deleted"); setDel(null); load(); meta.reload(); }
    catch (e) { toast(e.message, "bad"); }
  }
  const attrText = (p) => cfg.fields.filter((f) => p.attributes?.[f.key]).slice(0, 3).map((f) => `${f.label.split(" ")[0]}: ${p.attributes[f.key]}`).join(" · ");

  return (
    <>
      <PageHeader title="Products" subtitle={`Manage your ${cfg.label.toLowerCase()} catalogue — prices, units, stock levels and ${cfg.fields.slice(0, 3).map((f) => f.label.toLowerCase()).join(", ")}.`}>
        <button className="btn" onClick={() => meta.data && setForm({})}><Plus size={17} />Add product</button>
      </PageHeader>
      <Card flush>
        <div className="card-b row wrap" style={{ borderBottom: "1px solid var(--line)" }}>
          <div className="grow" style={{ minWidth: 220 }}><SearchBox value={q.search} onChange={(v) => setQ({ ...q, search: v, page: 1 })} placeholder="Search name, SKU, barcode, brand…" /></div>
          <select className="select" style={{ width: 180 }} value={q.category} onChange={(e) => setQ({ ...q, category: e.target.value, page: 1 })}>
            <option value="">All categories</option>{meta.data?.categories.map((c) => <option key={c}>{c}</option>)}</select>
          <select className="select" style={{ width: 160 }} value={q.status} onChange={(e) => setQ({ ...q, status: e.target.value, page: 1 })}>
            <option value="">All stock levels</option><option value="ok">In stock</option><option value="low_stock">Low stock</option><option value="out_of_stock">Out of stock</option>
            {cfg.features.expiry && <><option value="expiring_soon">Expiring soon</option><option value="expired">Expired</option></>}</select>
        </div>
        {err && <div className="card-b"><Alert tone="bad">{err}</Alert></div>}
        {!list ? <Spinner /> : list.total === 0 ? <Empty icon={Package} title={q.search || q.category || q.status ? "No matching products" : "No products yet"} text={q.search || q.category || q.status ? "Try clearing the filters." : `Add your first product, e.g. ${cfg.product_examples?.slice(0, 3).join(", ")}.`} action={!q.search && <button className="btn" onClick={() => setForm({})}><Plus size={16} />Add product</button>} /> :
          <div className="table-wrap" style={{ opacity: busy ? .6 : 1 }}><table className="t">
            <thead><tr><Th col="name">Product</Th><Th col="category">Category</Th><Th col="stock" cls="r">Stock</Th><Th col="cost_price" cls="r">Cost</Th><Th col="selling_price" cls="r">Price</Th>
              {cfg.features.expiry && <Th col="expiry_date">Expiry</Th>}<th>Supplier / Shelf</th><th>Status</th><th className="r">Actions</th></tr></thead>
            <tbody>{list.items.map((p) => (
              <tr key={p.id}>
                <td><div className="prod-cell"><ProductThumb name={p.name} image={p.image_url} color={cfg.accent} /><div><b>{p.name}</b><div className="small muted">{p.sku}{attrText(p) ? ` · ${attrText(p)}` : ""}</div></div></div></td>
                <td>{p.category}</td>
                <td className="r mono"><b>{num(p.stock)}</b> {unitLabel(p.unit)}<div className="small muted">min {num(p.min_stock)}</div></td>
                <td className="r mono">{inr(p.cost_price)}</td><td className="r mono"><b>{inr(p.selling_price)}</b></td>
                {cfg.features.expiry && <td className="nowrap">{p.expiry_date ? fdate(p.expiry_date) : "—"}</td>}
                <td className="small">{p.supplier_name || "—"}<div className="muted">{p.shelf_name || "No shelf"}</div></td>
                <td>{p.flags.length ? <FlagBadges flags={p.flags} /> : <Badge tone="ok">OK</Badge>}</td>
                <td className="r nowrap">
                  <button className="btn sec sm" onClick={() => setForm(p)}><Pencil size={14} />Update</button>{" "}
                  {cfg.features.variants && <button className="icon-btn" title="Add another size/colour" onClick={() => setForm({ ...p, id: undefined, sku: "", stock: 0 })}><Copy size={16} /></button>}
                  {user.role === "owner" && <button className="icon-btn" title="Delete" onClick={() => setDel(p)}><Trash2 size={16} /></button>}
                </td>
              </tr>))}</tbody></table></div>}
        {list && list.total > 0 && <Pager page={list.page} pages={list.pages} total={list.total} onPage={(page) => setQ({ ...q, page })} label="products" />}
      </Card>
      {form && meta.data && <ProductForm meta={meta.data} product={form.id || form.name ? form : null} onClose={() => setForm(null)} onSaved={() => { setForm(null); load(); meta.reload(); }} />}
      {del && <Modal size="narrow" title="Delete product?" onClose={() => setDel(null)} footer={<><button className="btn sec" onClick={() => setDel(null)}>Cancel</button><button className="btn danger" onClick={remove}>Delete</button></>}>
        <p><b>{del.name}</b> will be removed. If it has billing or purchase history it is archived instead so your records stay intact.</p></Modal>}
    </>
  );
}
