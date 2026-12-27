import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiError, call, token, type Me, type Session } from "./api";

type Auth = {
  me: Me | null;
  ready: boolean;
  signIn: (path: "/auth/login" | "/auth/register", body: object) => Promise<void>;
  signOut: () => void;
};
const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(!token.get());

  useEffect(() => {
    if (!token.get()) return;
    call<Me>("/auth/me")
      .then(setMe)
      .catch((e: ApiError) => e.status === 401 && token.set(null))
      .finally(() => setReady(true));
  }, []);

  const signIn = useCallback<Auth["signIn"]>(async (path, body) => {
    const s = await call<Session>(path, { method: "POST", json: body });
    token.set(s.access_token);
    setMe(s.user);
  }, []);
  const signOut = useCallback(() => {
    token.set(null);
    setMe(null);
  }, []);

  const value = useMemo(() => ({ me, ready, signIn, signOut }), [me, ready, signIn, signOut]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useAuth(): Auth {
  const auth = useContext(Context);
  if (!auth) throw new Error("useAuth needs an AuthProvider");
  return auth;
}
