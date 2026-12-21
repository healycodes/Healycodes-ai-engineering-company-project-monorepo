"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { navLinks } from "@/content/site";
import { ButtonLink } from "@/components/ui/ButtonLink";
import { Logo } from "./Logo";

export function SiteHeader() {
  const [open, setOpen] = useState(false);
  const headerRef = useRef<HTMLElement>(null);

  // Close on Escape or on a click outside the header.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    const onClick = (event: MouseEvent) => {
      if (headerRef.current && !headerRef.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("click", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("click", onClick);
    };
  }, [open]);

  const line = "w-4 h-0.5 bg-current transition-all duration-300";

  return (
    <header ref={headerRef} className="fixed top-0 left-0 w-full z-50 bg-slate-950/80 backdrop-blur-xl border-b border-slate-800/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-14">
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            className="flex flex-col justify-center items-center gap-1 w-9 h-9 rounded-lg bg-slate-900 border border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 transition-all"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="site-menu"
          >
            <span className={`${line} ${open ? "rotate-45 translate-y-1.5" : ""}`} />
            <span className={`${line} ${open ? "opacity-0" : ""}`} />
            <span className={`${line} ${open ? "-rotate-45 -translate-y-1.5" : ""}`} />
          </button>

          <div className="flex items-center gap-3 sm:gap-4">
            <ButtonLink href="/application" variant="pill" withArrow>
              Contact Us
            </ButtonLink>
            <Logo />
          </div>
        </div>
      </div>

      <nav
        id="site-menu"
        aria-label="Main"
        className={`${open ? "block" : "hidden"} bg-slate-950/95 border-b border-slate-800/80 px-6 pt-3 pb-5 space-y-2 backdrop-blur-2xl`}
      >
        {navLinks.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            onClick={() => setOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-300 hover:bg-slate-900 hover:text-blue-400 transition-colors"
          >
            {link.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
