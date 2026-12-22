"use client";

import { useEffect } from "react";
import { getToken, nextFromUrl } from "@/lib/session";

/** On /login and /register: someone who already has a token goes straight in. */
export function RedirectIfSignedIn() {
  useEffect(() => {
    if (getToken()) window.location.replace(nextFromUrl());
  }, []);
  return null;
}
