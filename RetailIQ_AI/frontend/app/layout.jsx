import "./globals.css";
import AuthProvider from "@/components/AuthProvider";
import { ToastProvider } from "@/components/ui";

export const metadata = {
  title: "Smart Grocery AI — Business Management Platform",
  description: "POS billing, inventory, purchases, AI demand forecasting and analytics for retail shops.",
};
export const viewport = { width: "device-width", initialScale: 1, themeColor: "#0e9f8e" };

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body><ToastProvider><AuthProvider>{children}</AuthProvider></ToastProvider></body>
    </html>
  );
}
