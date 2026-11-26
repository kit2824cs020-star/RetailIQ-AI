"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { X, Search, Inbox, CheckCircle2, AlertTriangle, ChevronLeft, ChevronRight } from "lucide-react";
import { FLAG_LABEL } from "@/lib/format";

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-h">
      <div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>
      {children && <div className="row wrap">{children}</div>}
    </div>
  );
}
export const Card = ({ title, action, children, flush, className = "" }) => (
  <section className={`card ${className}`}>
    {(title || action) && <div className="card-h"><h3>{title}</h3>{action}</div>}
    <div className={flush ? "card-p0" : "card-b"}>{children}</div>
  </section>
);
export const Stat = ({ icon: Icon, label, value, sub, tone = "" }) => (
  <div className="card stat">
    <div className={`ic ${tone}`}>{Icon && <Icon size={22} />}</div>
    <div className="grow"><div className="l">{label}</div><div className="v mono">{value}</div>{sub && <div className="s">{sub}</div>}</div>
  </div>
);
export const Badge = ({ tone = "", children }) => <span className={`badge ${tone}`}>{children}</span>;
export const FlagBadges = ({ flags = [] }) => (
  <>{flags.map((f) => <Badge key={f} tone={f === "out_of_stock" || f === "expired" ? "bad" : "warn"}>{FLAG_LABEL[f]}</Badge>)}</>
);
export const Spinner = ({ label = "Loading…" }) => <div className="loading"><span className="spin" />{label}</div>;
export const Empty = ({ icon: Icon = Inbox, title, text, action }) => (
  <div className="empty"><div className="ic"><Icon size={26} /></div><h4>{title}</h4><div>{text}</div>{action && <div style={{ marginTop: 14 }}>{action}</div>}</div>
);
export const Alert = ({ tone = "", icon, children }) => (
  <div className={`alert ${tone}`}>{icon || (tone === "ok" ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />)}<div>{children}</div></div>
);
export const Field = ({ label, hint, error, children, full }) => (
  <div className={`field ${full ? "full" : ""}`}>{label && <label>{label}</label>}{children}{hint && !error && <span className="hint">{hint}</span>}{error && <span className="err">{error}</span>}</div>
);
export const SearchBox = ({ value, onChange, placeholder = "Search…" }) => (
  <div className="search"><Search size={16} /><input className="input" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} /></div>
);
export function Modal({ title, onClose, children, footer, size = "" }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="modal-bg noprint-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className={`modal ${size}`} role="dialog" aria-modal="true">
        <div className="modal-h noprint"><h3>{title}</h3><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={20} /></button></div>
        <div className="modal-b">{children}</div>
        {footer && <div className="modal-f noprint">{footer}</div>}
      </div>
    </div>
  );
}
export function Pager({ page, pages, total, onPage, label = "records" }) {
  return (
    <div className="pager">
      <span>{total} {label}</span>
      <div className="row">
        <button className="btn sec sm" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft size={15} />Prev</button>
        <span>Page {page} / {pages}</span>
        <button className="btn sec sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next<ChevronRight size={15} /></button>
      </div>
    </div>
  );
}
export const Tabs = ({ value, onChange, items }) => (
  <div className="tabs">{items.map((t) => <button key={t.value} className={value === t.value ? "on" : ""} onClick={() => onChange(t.value)}>{t.label}</button>)}</div>
);
export const Bar = ({ pct }) => <div className="bar"><i style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} /></div>;

const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((message, tone = "ok") => {
    const id = Math.random().toString(36).slice(2);
    setItems((x) => [...x, { id, message, tone }]);
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), 4500);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">{items.map((t) => <div key={t.id} className={`toast ${t.tone}`}>{t.message}</div>)}</div>
    </ToastCtx.Provider>
  );
}
const PALETTE = ["#0e9f8e", "#2563eb", "#d97706", "#c026d3", "#e11d48", "#16a34a", "#7c3aed", "#0891b2"];
export function ProductThumb({ name = "?", image, color }) {
  const c = color || PALETTE[[...name].reduce((a, ch) => a + ch.charCodeAt(0), 0) % PALETTE.length];
  return <div className="thumb" style={{ background: c }}>{image ? <img src={image} alt="" onError={(e) => (e.currentTarget.style.display = "none")} /> : null}<span style={{ position: image ? "absolute" : "static" }}>{!image && name.trim().charAt(0).toUpperCase()}</span></div>;
}
// Hook: load data with loading/error state
export function useLoad(fn, deps = []) {
  const [state, set] = useState({ loading: true, data: null, error: null });
  const reload = useCallback(async () => {
    set((s) => ({ ...s, loading: true, error: null }));
    try { set({ loading: false, data: await fn(), error: null }); } catch (e) { set({ loading: false, data: null, error: e.message }); }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { reload(); }, [reload]);
  return { ...state, reload };
}
