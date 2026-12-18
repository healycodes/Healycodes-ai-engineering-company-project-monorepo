"use client";

import Link from "next/link";

/**
 * Route-level error boundary for the backoffice. Staff see what happened and
 * what to do next; the raw error stays out of the UI.
 */
export default function ErrorPage({ retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return (
    <section role="alert" className="mx-auto max-w-xl rounded-xl border border-rose-200 bg-rose-50 p-6 text-center space-y-4">
      <h1 className="text-xl font-semibold text-rose-900">This view couldn’t load</h1>
      <p className="text-sm text-rose-800">
        Something unexpected went wrong while building this page. Try again, or go back to the
        dashboard. If it keeps happening, contact Nexova IT support.
      </p>
      <div className="flex flex-wrap justify-center gap-2">
        <button type="button" onClick={() => retry()}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700">
          Try again
        </button>
        <Link href="/" className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50">
          Back to dashboard
        </Link>
      </div>
    </section>
  );
}
