"use client";

import { useEffect } from "react";
import { getToken, safeNext } from "@/lib/auth";

/** On /login and /register: someone who already has a token goes straight in. */
export function RedirectIfSignedIn() {
  useEffect(() => {
    if (getToken()) {
      window.location.replace(safeNext(new URLSearchParams(window.location.search).get("next")));
    }
  }, []);
  return null;
}
