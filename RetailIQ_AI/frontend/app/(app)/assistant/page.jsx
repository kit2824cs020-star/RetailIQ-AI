"use client";
import { useEffect, useRef, useState } from "react";
import { Send, Bot, Database } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import { Card, PageHeader } from "@/components/ui";

const SUGGEST = ["What are my total sales today?", "Which products are running out of stock?", "What are my best-selling products?", "Which products should I purchase today?",
  "How much inventory value do I currently have?", "Which products are expiring soon?", "What were my total purchases this month?", "Which products are expected to have higher demand next week?", "How much profit did my shop generate this month?"];

export default function Assistant() {
  const { business } = useAuth();
  const [msgs, setMsgs] = useState([{ role: "assistant", content: `Hi! I'm your AI assistant for ${business.name}. Ask me anything about your sales, stock, purchases, profit, forecasts or festivals — I answer from your real store data.` }]);
  const [text, setText] = useState(""); const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  async function send(q) {
    const message = (q ?? text).trim();
    if (!message || busy) return;
    setText(""); const history = msgs.slice(-6).map(({ role, content }) => ({ role, content }));
    setMsgs((m) => [...m, { role: "user", content: message }]); setBusy(true);
    try {
      const r = await api("/assistant/chat", { method: "POST", body: { message, history } });
      setMsgs((m) => [...m, { role: "assistant", content: r.answer, source: r.source, note: r.note }]);
    } catch (e) { setMsgs((m) => [...m, { role: "assistant", content: `Sorry, I couldn't answer that: ${e.message}`, error: true }]); } finally { setBusy(false); }
  }
  return (
    <>
      <PageHeader title="AI Assistant" subtitle="Ask in plain English (or Tamil). Every number comes from your live database." />
      <Card flush className="chat">
        <div className="chat-log">
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role === "user" ? "u" : "a"}`}>
              {m.role === "assistant" && <div className="row small muted" style={{ marginBottom: 4 }}><Bot size={14} />Assistant{m.source && <> · <Database size={12} />{m.source.startsWith("gemini") ? "Gemini + your data" : "your data"}</>}</div>}
              {m.content}{m.note && <div className="small muted" style={{ marginTop: 6 }}>{m.note}</div>}
            </div>))}
          {busy && <div className="msg a"><span className="spin" /> Looking at your data…</div>}
          <div ref={end} />
        </div>
        {msgs.length <= 1 && <div className="chips" style={{ padding: "0 18px 12px" }}>{SUGGEST.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}</div>}
        <form className="row" style={{ padding: 14, borderTop: "1px solid var(--line)" }} onSubmit={(e) => { e.preventDefault(); send(); }}>
          <input className="input" value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask about sales, stock, purchases, profit, forecasts…" autoFocus />
          <button className="btn" disabled={busy || !text.trim()}><Send size={16} />Send</button>
        </form>
      </Card>
    </>
  );
}
