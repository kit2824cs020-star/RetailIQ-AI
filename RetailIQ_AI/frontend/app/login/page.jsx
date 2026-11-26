"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogIn } from "lucide-react";
import AuthArt from "@/components/AuthArt";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Alert, Field } from "@/components/ui";

export default function Login() {
  const { applySession } = useAuth();
  const router = useRouter();
  const [f, setF] = useState({ email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault(); setErr("");
    if (!f.email || !f.password) return setErr("Enter your email and password.");
    setBusy(true);
    try { applySession(await api("/auth/login", { method: "POST", body: f })); router.replace("/"); }
    catch (x) { setErr(x.message); } finally { setBusy(false); }
  }
  return (
    <div className="auth">
      <AuthArt />
      <div className="auth-form">
        <form className="auth-box col gap-l" onSubmit={submit}>
          <div><h1 style={{ fontSize: 28 }}>Welcome back</h1><p className="muted">Sign in to your store dashboard.</p></div>
          {err && <Alert tone="bad">{err}</Alert>}
          <Field label="Email"><input className="input" type="email" autoComplete="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} placeholder="you@yourshop.com" /></Field>
          <Field label="Password"><input className="input" type="password" autoComplete="current-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} placeholder="••••••••" /></Field>
          <button className="btn lg block" disabled={busy}><LogIn size={18} />{busy ? "Signing in…" : "Sign in"}</button>
          <p className="muted center">New here? <Link href="/register">Create your store account</Link></p>
        </form>
      </div>
    </div>
  );
}
