"use client";
import { Printer } from "lucide-react";
import { Modal } from "@/components/ui";
import { fdate, inr, num, unitLabel } from "@/lib/format";

export function Receipt({ bill, business }) {
  const s = business.settings || {};
  const t = new Date(bill.created_at);
  return (
    <div className="receipt">
      <h2>{business.name}</h2>
      {business.address && <div className="c">{business.address}</div>}
      {business.phone && <div className="c">Ph: {business.phone}</div>}
      {s.gstin && <div className="c">GSTIN: {s.gstin}</div>}
      <hr />
      <div>Bill No: <b>{bill.bill_no}</b></div>
      <div>Date: {fdate(bill.date)} {t.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}</div>
      {bill.customer_name && <div>Customer: {bill.customer_name}</div>}
      <hr />
      <table><thead><tr><th>Item</th><th className="r">Qty</th><th className="r">Rate</th><th className="r">Amt</th></tr></thead>
        <tbody>{bill.items.map((l, i) => (
          <tr key={i}><td>{l.name}</td><td className="r">{num(l.entered_quantity ?? l.quantity)} {unitLabel(l.entered_unit || l.unit)}</td><td className="r">{num(l.unit_price)}</td><td className="r">{num(l.line_total)}</td></tr>))}</tbody></table>
      <hr />
      <table><tbody>
        <tr><td>Subtotal</td><td className="r">{inr(bill.subtotal)}</td></tr>
        {bill.discount > 0 && <tr><td>Discount</td><td className="r">-{inr(bill.discount)}</td></tr>}
        {bill.tax > 0 && <tr><td>Tax</td><td className="r">{inr(bill.tax)}</td></tr>}
        <tr><td><b>TOTAL</b></td><td className="r"><b>{inr(bill.total)}</b></td></tr>
        <tr><td>Paid by</td><td className="r">{bill.payment_method.toUpperCase()}</td></tr>
      </tbody></table>
      <hr /><div className="c">{s.receipt_footer || "Thank you! Visit again."}</div>
      {bill.status === "void" && <div className="c"><b>*** VOID ***</b></div>}
    </div>
  );
}

export default function ReceiptModal({ bill, business, onClose }) {
  return (
    <Modal size="narrow" title={`Receipt ${bill.bill_no}`} onClose={onClose}
      footer={<><button className="btn sec" onClick={onClose}>Close</button><button className="btn" onClick={() => window.print()}><Printer size={16} />Print receipt</button></>}>
      <div className="print-area"><Receipt bill={bill} business={business} /></div>
    </Modal>
  );
}
