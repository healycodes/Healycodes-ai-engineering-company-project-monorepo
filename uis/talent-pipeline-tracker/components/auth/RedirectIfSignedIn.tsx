"use client";

import { useEffect } from "react";
import { getToken, nextFromUrl } from "@/lib/session";

/**
 * On /login and /register: someone who already has a token goes straight in.
 * /forgot-password and /reset-password stay reachable (an emailed link must work even when signed in).
 */
export function RedirectIfSignedIn() {
  useEffect(() => {
    const path = window.location.pathname;
    if (!path.startsWith("/login") && !path.startsWith("/register")) return;
    if (getToken()) window.location.replace(nextFromUrl());
  }, []);
  return null;
}
