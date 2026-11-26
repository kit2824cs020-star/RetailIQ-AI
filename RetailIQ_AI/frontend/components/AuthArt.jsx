import { Sparkles, ShieldCheck, BrainCircuit, ReceiptText } from "lucide-react";
export default function AuthArt() {
  return (
    <div className="auth-art">
      <div className="row" style={{ fontWeight: 700, fontSize: 18 }}><Sparkles /> Smart Grocery AI</div>
      <div>
        <h1>Run your whole shop from one intelligent dashboard.</h1>
        <ul>
          <li><ReceiptText size={20} /> POS billing with printable receipts &amp; automatic stock deduction</li>
          <li><BrainCircuit size={20} /> AI demand forecasts, stock-out alerts and BUY TODAY lists</li>
          <li><ShieldCheck size={20} /> Private to your store — secure sign-in, audited stock changes</li>
        </ul>
      </div>
      <div style={{ opacity: .75, fontSize: 13 }}>For grocery, fashion, electronics, pharmacy, bakery and more.</div>
    </div>
  );
}
