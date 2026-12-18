import Link from "next/link";

export default function NotFound() {
  return (
    <section className="mx-auto max-w-xl rounded-xl border border-slate-200 bg-white p-6 text-center space-y-4 shadow-sm">
      <h1 className="text-xl font-semibold text-slate-900">Page not found</h1>
      <p className="text-sm text-slate-600">This backoffice view doesn’t exist.</p>
      <Link href="/" className="inline-block rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700">
        Back to dashboard
      </Link>
    </section>
  );
}
