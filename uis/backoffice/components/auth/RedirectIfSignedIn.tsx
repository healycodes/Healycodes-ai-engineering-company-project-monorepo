"use client";

import { useEffect } from "react";
import { getToken, safeNext } from "@/lib/auth";

/**
 * On /login and /register: someone who already has a token goes straight in.
 * /forgot-password and /reset-password stay reachable (an emailed link must work even when signed in).
 */
export function RedirectIfSignedIn() {
  useEffect(() => {
    const path = window.location.pathname;
    if (!path.startsWith("/login") && !path.startsWith("/register")) return;
    if (getToken()) {
      window.location.replace(safeNext(new URLSearchParams(window.location.search).get("next")));
    }
  }, []);
  return null;
}
