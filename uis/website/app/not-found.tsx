import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/layout/Logo";

export const metadata: Metadata = { title: "Page not found" };

/** Replaces the old static 404.html: always gives a way back home or to contact. */
export default function NotFound() {
  return (
    <main className="min-h-screen flex items-center justify-center px-4">
      <div className="max-w-md text-center space-y-6">
        <div className="flex justify-center"><Logo /></div>
        <p className="text-blue-400 font-semibold text-xs uppercase tracking-widest">Error 404</p>
        <h1 className="text-3xl font-heading font-bold text-white">We couldn&apos;t find that page</h1>
        <p className="text-slate-400 text-sm font-light">
          The link may be old or mistyped. You can go back to the home page or send us a message and we&apos;ll help.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <Link href="/" className="px-5 py-3 rounded-xl text-sm font-bold text-white bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500">
            Back to home
          </Link>
          <Link href="/application" className="px-5 py-3 rounded-xl text-sm font-medium text-slate-200 border border-slate-700 hover:bg-slate-900">
            Contact us
          </Link>
        </div>
      </div>
    </main>
  );
}
