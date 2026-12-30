"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { getMe, getToken, onAuthChange, sendToLogin, type Me } from "@/lib/auth";
import { setTelemetryUser } from "@/lib/telemetry";

interface Session {
  me: Me;
  refresh: () => Promise<void>;
  setMe: (me: Me) => void;
}

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession must be used inside <RequireAuth>.");
  return session;
}

/**
 * Client-side route guard for every internal view.
 * No token → /login. Token present → GET /auth/me; a 401 there (expired,
 * tampered, deleted user) also clears the token and goes to /login.
 * Next.js middleware can't read localStorage, so the check runs here.
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!getToken()) {
      sendToLogin();
      return;
    }
    try {
      const user = await getMe();
      setTelemetryUser(user.uuid);
      setMe(user);
      setError(null);
    } catch (e) {
      setError((e as Error).message); // 401s already redirected inside authFetch
    }
  }, []);

  useEffect(() => {
    // Async check: state is only set after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
    // Logged out in this or another tab → leave protected views.
    return onAuthChange(() => {
      if (!getToken()) sendToLogin();
    });
  }, [refresh]);

  if (error) {
    return (
      <div className="grid min-h-screen place-items-center p-6">
        <div role="alert" className="max-w-md rounded-xl border border-rose-200 bg-white p-6 text-center shadow-sm">
          <p className="font-semibold text-slate-900">We couldn&apos;t check your session</p>
          <p className="mt-2 text-sm text-slate-600">{error}</p>
          <button
            type="button"
            onClick={() => void refresh()}
            className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
          >
            Try again
          </button>
        </div>
      </div>
    );
  }

  if (!me) {
    return (
      <div className="grid min-h-screen place-items-center" aria-busy="true">
        <p className="text-sm text-slate-500">Checking your session…</p>
      </div>
    );
  }

  return <SessionContext.Provider value={{ me, refresh, setMe }}>{children}</SessionContext.Provider>;
}
