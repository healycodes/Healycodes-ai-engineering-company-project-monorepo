"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { Spinner } from "@/components/ui/Feedback";
import { errorMessage, getMe } from "@/lib/api";
import { getToken, onAuthChange, sendToLogin } from "@/lib/session";
import type { Me } from "@/types/auth";

interface Session {
  me: Me;
  setMe: (me: Me) => void;
}

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession must be used inside <RequireAuth>.");
  return session;
}

/**
 * Client route guard for every tracker view. No token → /login.
 * With a token, GET /auth/me confirms it; a 401 there clears it and goes to /login.
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);

  const check = useCallback(async () => {
    if (!getToken()) {
      sendToLogin();
      return;
    }
    try {
      setMe(await getMe());
      setError(null);
    } catch (err) {
      setError(errorMessage(err)); // 401s already redirected in lib/api.ts
    }
  }, []);

  useEffect(() => {
    // Async check: state is only set after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void check();
    return onAuthChange(() => {
      if (!getToken()) sendToLogin();
    });
  }, [check]);

  if (error) {
    return (
      <div className="grid flex-1 place-items-center p-6">
        <div role="alert" className="card max-w-md space-y-3 p-6 text-center">
          <p className="font-semibold text-slate-900">We couldn’t check your session</p>
          <p className="text-sm text-slate-600">{error}</p>
          <button type="button" onClick={() => void check()} className="btn btn-primary">
            Try again
          </button>
        </div>
      </div>
    );
  }
  if (!me) {
    return (
      <div className="grid flex-1 place-items-center p-6">
        <Spinner label="Checking your session…" />
      </div>
    );
  }
  return <SessionContext.Provider value={{ me, setMe }}>{children}</SessionContext.Provider>;
}
