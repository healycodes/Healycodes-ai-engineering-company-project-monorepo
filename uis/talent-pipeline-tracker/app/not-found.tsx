import Link from "next/link";

export default function NotFound() {
  return (
    <div className="card mx-auto my-10 max-w-xl space-y-4 p-6 text-center">
      <h1 className="text-xl font-semibold text-slate-900">Page not found</h1>
      <p className="text-sm text-slate-600">
        This page doesn’t exist or the link is out of date.
      </p>
      <Link href="/" className="btn btn-primary">
        Back to pipeline
      </Link>
    </div>
  );
}
