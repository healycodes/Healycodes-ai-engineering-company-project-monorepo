"use client";

import { useEffect, useState } from "react";
import { createFormTracker, type FormTracker } from "@/lib/telemetry";

/** Records mistakes and abandoned visits of a form. See createFormTracker() for each method. */
export function useFormTelemetry(form: string): FormTracker {
  const [tracker] = useState(() => createFormTracker(form));
  useEffect(() => {
    window.addEventListener("pagehide", tracker.left);
    return () => {
      window.removeEventListener("pagehide", tracker.left);
      tracker.left(); // moved to another page of the backoffice
    };
  }, [tracker]);
  return tracker;
}
