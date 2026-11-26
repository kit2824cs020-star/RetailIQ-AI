"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LayoutDashboard, ReceiptText, History, Package, Warehouse, LayoutGrid, Truck, Users, BarChart3, BrainCircuit,
  ShoppingCart, PartyPopper, Bot, Settings, LogOut, Menu, Sparkles, X, ClipboardList } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Spinner } from "@/components/ui";

const NAV = [
  { sec: "Overview" },
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { sec: "Sell" },
  { href: "/billing", label: "POS Billing", icon: ReceiptText },
  { href: "/sales", label: "Sales History", icon: History },
  { sec: "Stock" },
  { href: "/products", label: "Products", icon: Package },
  { href: "/inventory", label: "Inventory", icon: Warehouse },
  { href: "/shelves", label: "Shelves", icon: LayoutGrid },
  { href: "/purchases", label: "Purchases", icon: ClipboardList },
  { href: "/suppliers", label: "Suppliers", icon: Truck },
  { sec: "Intelligence" },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/forecasts", label: "DNN Forecasts", icon: BrainCircuit },
  { href: "/buy-today", label: "Buy Today", icon: ShoppingCart },
  { href: "/festivals", label: "Festival Signals", icon: PartyPopper },
  { href: "/assistant", label: "AI Assistant", icon: Bot },
  { sec: "Account" },
  { href: "/settings", label: "Settings", icon: Settings },
];

export default function Shell({ children }) {
  const { loading, user, business, signOut } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => { setOpen(false); }, [path]);
  useEffect(() => {
    if (business?.config?.accent) document.documentElement.style.setProperty("--accent", business.config.accent);
  }, [business]);

  if (loading || !user) return <Spinner label="Loading your store…" />;
  const active = (h) => (h === "/" ? path === "/" : path.startsWith(h));

  return (
    <div className="shell">
      <div className={`scrim ${open ? "open" : ""}`} onClick={() => setOpen(false)} />
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand"><div className="logo"><Sparkles size={18} /></div>Smart Grocery AI</div>
        <div className="side-store"><b>{business.name}</b><span>{business.category_label}</span></div>
        <nav className="nav">
          {NAV.map((n, i) => n.sec ? <div key={i} className="sec">{n.sec}</div> :
            <Link key={n.href} href={n.href} className={active(n.href) ? "active" : ""}><n.icon size={18} />{n.label}</Link>)}
        </nav>
        <div className="side-foot">
          <div className="grow"><div style={{ color: "#fff", fontWeight: 600 }}>{user.name}</div><div style={{ fontSize: 12, color: "#8fc5bf" }}>{user.role}</div></div>
          <button className="icon-btn" style={{ color: "#cfe8e5" }} title="Sign out" onClick={() => signOut()}><LogOut size={18} /></button>
        </div>
      </aside>
      <div className="main">
        <div className="topbar noprint">
          <button className="icon-btn" onClick={() => setOpen(!open)} aria-label="Menu">{open ? <X /> : <Menu />}</button>
          <b>{business.name}</b>
        </div>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
