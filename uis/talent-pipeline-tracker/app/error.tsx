"use client";

import Link from "next/link";

/**
 * Route-level error boundary. Any unexpected render error lands here instead
 * of a blank page. The raw error is never shown to the user.
 */
export default function ErrorPage({ retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return (
    <div role="alert" className="card mx-auto my-10 max-w-xl space-y-4 p-6 text-center">
      <h1 className="text-xl font-semibold text-slate-900">Something went wrong on this page</h1>
      <p className="text-sm text-slate-600">
        The candidate pipeline hit an unexpected problem. Your saved data is safe. Try again, or go
        back to the pipeline. If it keeps happening, contact Nexova IT support.
      </p>
      <div className="flex flex-wrap justify-center gap-2">
        <button type="button" onClick={() => retry()} className="btn btn-primary">
          Try again
        </button>
        <Link href="/" className="btn btn-secondary">
          Back to pipeline
        </Link>
      </div>
    </div>
  );
}
