"use client";

import Link from "next/link";

/**
 * Route-level error boundary. An unexpected render error lands here instead of
 * a blank page. The raw error is never shown to visitors.
 */
export default function ErrorPage({ retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return (
    <main role="alert" className="min-h-screen flex items-center justify-center px-4">
      <div className="max-w-md text-center space-y-6">
        <h1 className="text-2xl font-heading font-bold text-white">Something went wrong on this page</h1>
        <p className="text-slate-400 text-sm font-light">
          Please try again. If it keeps happening, go back to the home page or contact us another way.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <button type="button" onClick={() => retry()}
            className="px-5 py-3 rounded-xl text-sm font-bold text-white bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500">
            Try again
          </button>
          <Link href="/" className="px-5 py-3 rounded-xl text-sm font-medium text-slate-200 border border-slate-700 hover:bg-slate-900">
            Back to home
          </Link>
        </div>
      </div>
    </main>
  );
}
