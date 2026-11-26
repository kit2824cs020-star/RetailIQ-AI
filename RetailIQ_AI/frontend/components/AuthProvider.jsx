"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, tokenStore, setUnauthorizedHandler } from "@/lib/api";

const Ctx = createContext(null);
export const useAuth = () => useContext(Ctx);

export default function AuthProvider({ children }) {
  const [state, setState] = useState({ loading: true, user: null, business: null });
  const router = useRouter();

  const applySession = useCallback((s) => {
    tokenStore.set(s.access_token);
    setState({ loading: false, user: s.user, business: s.business });
  }, []);

  const signOut = useCallback(async (call = true) => {
    if (call && tokenStore.get()) { try { await api("/auth/logout", { method: "POST" }); } catch { /* token may already be invalid */ } }
    tokenStore.clear();
    setState({ loading: false, user: null, business: null });
    router.replace("/login");
  }, [router]);

  const refresh = useCallback(async () => {
    const me = await api("/auth/me");
    setState({ loading: false, user: me.user, business: me.business });
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => signOut(false));
    if (!tokenStore.get()) { setState({ loading: false, user: null, business: null }); return; }
    refresh().catch(() => { tokenStore.clear(); setState({ loading: false, user: null, business: null }); });
  }, [refresh, signOut]);

  return <Ctx.Provider value={{ ...state, applySession, signOut, refresh }}>{children}</Ctx.Provider>;
}
