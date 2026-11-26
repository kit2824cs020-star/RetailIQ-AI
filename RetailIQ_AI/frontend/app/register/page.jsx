"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Alert, Field, Spinner } from "@/components/ui";
import AuthArt from "@/components/AuthArt";
import { ArrowLeft, ArrowRight, Rocket } from "lucide-react";

export default function Register() {
  const { applySession } = useAuth();
  const router = useRouter();
  const [cats, setCats] = useState(null);
  const [step, setStep] = useState(1);
  const [f, setF] = useState({ category: "", business_name: "", address: "", owner_name: "", email: "", phone: "", password: "", confirm: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => { api("/business/categories").then(setCats).catch((e) => setErr(e.message)); }, []);

  function next() {
    setErr("");
    if (step === 1 && !f.category) return setErr("Choose the type of business you run.");
    if (step === 2 && !f.business_name.trim()) return setErr("Enter your shop name.");
    setStep(step + 1);
  }
  async function submit(e) {
    e.preventDefault(); setErr("");
    if (!f.owner_name.trim()) return setErr("Enter the owner's name.");
    if (!/^\S+@\S+\.\S+$/.test(f.email)) return setErr("Enter a valid email address.");
    if (f.password.length < 8 || !/\d/.test(f.password) || !/[A-Za-z]/.test(f.password)) return setErr("Password needs 8+ characters with letters and numbers.");
    if (f.password !== f.confirm) return setErr("Passwords do not match.");
    setBusy(true);
    try {
      const { confirm, ...body } = f;
      applySession(await api("/auth/register", { method: "POST", body }));
      router.replace("/");
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  }
  const chosen = cats?.find((c) => c.key === f.category);

  return (
    <div className="auth">
      <AuthArt />
      <div className="auth-form">
        <form className="auth-box col gap-l" onSubmit={submit}>
          <div><h1 style={{ fontSize: 28 }}>Create your store account</h1><p className="muted">Step {step} of 3 — your app adapts to your business type.</p></div>
          <div className="steps"><i className="on" /><i className={step >= 2 ? "on" : ""} /><i className={step >= 3 ? "on" : ""} /></div>
          {err && <Alert tone="bad">{err}</Alert>}

          {step === 1 && (!cats ? <Spinner /> :
            <div className="cat-grid">
              {cats.map((c) => (
                <button type="button" key={c.key} className={`cat-card ${f.category === c.key ? "on" : ""}`} onClick={() => setF({ ...f, category: c.key })}>
                  <img src={c.image_url} alt="" /><div className="t"><b>{c.label}</b><span>{c.description}</span></div>
                </button>))}
            </div>)}

          {step === 2 && (
            <div className="form-grid">
              <Field full label="Business / shop name *"><input className="input" value={f.business_name} onChange={set("business_name")} placeholder={`e.g. Belcia ${chosen?.label?.split(" ")[0] || "Store"}`} autoFocus /></Field>
              <Field full label="Shop address"><textarea className="textarea" rows={3} value={f.address} onChange={set("address")} placeholder="Street, area, city, PIN" /></Field>
              {chosen && <div className="full alert ok">Selected type: <b>{chosen.label}</b> — product fields, units and dashboard will be tailored for it.</div>}
            </div>)}

          {step === 3 && (
            <div className="form-grid">
              <Field label="Owner name *"><input className="input" value={f.owner_name} onChange={set("owner_name")} autoComplete="name" /></Field>
              <Field label="Phone number"><input className="input" value={f.phone} onChange={set("phone")} inputMode="tel" autoComplete="tel" /></Field>
              <Field full label="Email address *"><input className="input" type="email" value={f.email} onChange={set("email")} autoComplete="email" /></Field>
              <Field label="Password *" hint="8+ characters, letters and numbers"><input className="input" type="password" value={f.password} onChange={set("password")} autoComplete="new-password" /></Field>
              <Field label="Confirm password *"><input className="input" type="password" value={f.confirm} onChange={set("confirm")} autoComplete="new-password" /></Field>
            </div>)}

          <div className="row between">
            {step > 1 ? <button type="button" className="btn sec" onClick={() => setStep(step - 1)}><ArrowLeft size={16} />Back</button> : <span />}
            {step < 3 ? <button type="button" className="btn" onClick={next}>Continue<ArrowRight size={16} /></button>
              : <button className="btn" disabled={busy}><Rocket size={16} />{busy ? "Creating…" : "Create store"}</button>}
          </div>
          <p className="muted center">Already registered? <Link href="/login">Sign in</Link></p>
        </form>
      </div>
    </div>
  );
}
