export const inr = (n, d = 2) => "₹" + Number(n || 0).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
export const inrC = (n) => {
  n = Number(n || 0); const a = Math.abs(n);
  if (a >= 1e7) return "₹" + (n / 1e7).toFixed(2) + " Cr";
  if (a >= 1e5) return "₹" + (n / 1e5).toFixed(2) + " L";
  if (a >= 1e3) return "₹" + (n / 1e3).toFixed(1) + "k";
  return "₹" + n.toFixed(0);
};
export const num = (n, d = 2) => Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: d });
export const fdate = (s) => (s ? new Date(s.length === 10 ? s + "T00:00:00" : s).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—");
export const ftime = (s) => (s ? new Date(s).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");
export const iso = (d) => { const x = new Date(d); x.setMinutes(x.getMinutes() - x.getTimezoneOffset()); return x.toISOString().slice(0, 10); };
export const todayIso = () => iso(new Date());
export const daysAgoIso = (n) => { const d = new Date(); d.setDate(d.getDate() - n); return iso(d); };
export const UNIT_LABEL = { pcs: "pcs", packet: "packet", bottle: "bottle", box: "box", dozen: "dozen", pair: "pair", set: "set", meter: "m", strip: "strip", kg: "kg", g: "g", l: "L", ml: "mL" };
export const unitLabel = (u) => UNIT_LABEL[u] || u;
// compatible units a bill/purchase line may be entered in for a product unit
export const entryUnits = (u) => ({ kg: ["kg", "g"], g: ["g", "kg"], l: ["l", "ml"], ml: ["ml", "l"] }[u] || [u]);
export const FLAG_LABEL = { out_of_stock: "Out of stock", low_stock: "Low stock", expired: "Expired", expiring_soon: "Expiring soon" };
