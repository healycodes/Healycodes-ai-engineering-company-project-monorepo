"use client";

import { useEffect } from "react";
import { trackError } from "@/lib/telemetry";

/** Shown when a page crashes while drawing. */
export default function ErrorPage({ error, reset }: { error: Error; reset: () => void }) {
  useEffect(() => trackError(error, "error_boundary"), [error]);
  return (
    <div className="grid min-h-screen place-items-center p-6">
      <div role="alert" className="max-w-md rounded-xl border border-rose-200 bg-white p-6 text-center shadow-sm">
        <p className="font-semibold text-slate-900">This page stopped working</p>
        <p className="mt-2 text-sm text-slate-600">The technology team can see that it happened. Try again, or go back to the dashboard.</p>
        <button type="button" onClick={reset} className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">
          Try again
        </button>
      </div>
    </div>
  );
}
