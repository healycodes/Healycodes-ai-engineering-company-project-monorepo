"use client";

import { ButtonLink } from "@/components/ui/ButtonLink";
import { Container } from "@/components/ui/Container";
import { errorPages } from "@/content/site";

/**
 * Route-level error boundary for the public site. Visitors see a friendly
 * message and a way forward, never a stack trace.
 */
export default function ErrorPage({ retry }: { error: Error & { digest?: string }; retry: () => void }) {
  const copy = errorPages.error;
  return (
    <main role="alert" className="min-h-screen flex items-center justify-center">
      <Container size="narrow" className="text-center space-y-5">
        <h1 className="font-heading text-3xl font-bold text-white">{copy.title}</h1>
        <p className="text-slate-400">{copy.body}</p>
        <div className="flex flex-wrap justify-center gap-3">
          <button type="button" onClick={() => retry()}
            className="inline-flex items-center justify-center rounded-xl px-4 py-3 text-sm font-heading font-bold text-white bg-blue-600 hover:bg-blue-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-400">
            {copy.retryLabel}
          </button>
          <ButtonLink href="/" variant="secondary" size="sm">{copy.homeLabel}</ButtonLink>
          <ButtonLink href="/application" variant="secondary" size="sm">{copy.contactLabel}</ButtonLink>
        </div>
      </Container>
    </main>
  );
}
