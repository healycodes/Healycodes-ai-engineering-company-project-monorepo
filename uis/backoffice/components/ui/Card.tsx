import type { ReactNode } from "react";
import { Source } from "./Source";

interface CardProps {
  title?: string;
  source?: string | string[];
  children: ReactNode;
  className?: string;
}

export function Card({ title, source, children, className = "" }: CardProps) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {(title || source) && (
        <header className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
          {title && <h2 className="text-sm font-semibold text-slate-900">{title}</h2>}
          {source && <Source fn={source} />}
        </header>
      )}
      {children}
    </section>
  );
}
