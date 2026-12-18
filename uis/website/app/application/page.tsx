import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { ContactForm } from "@/components/contact/ContactForm";
import { Logo } from "@/components/layout/Logo";
import { SiteFooter } from "@/components/layout/SiteFooter";
import { Icon } from "@/components/ui/Icon";

export const metadata: Metadata = {
  title: "Contact Us",
  description: "Ask Nexova Solutions about talent selection, support outsourcing or corporate training.",
};

export default function ApplicationPage() {
  return (
    <>
      <header className="fixed top-0 left-0 w-full z-50 bg-slate-950/80 backdrop-blur-xl border-b border-slate-800/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between h-14">
          <Link href="/" className="text-sm font-medium text-slate-400 hover:text-white transition-colors flex items-center gap-2">
            <Icon name="arrowLeft" className="h-3.5 w-3.5" /> Back to Homepage
          </Link>
          <Logo />
        </div>
      </header>

      <main className="pt-32 pb-24 px-4 sm:px-6 lg:px-8 max-w-3xl mx-auto">
        <div className="text-center mb-10">
          <span className="text-blue-400 font-semibold text-xs uppercase tracking-widest">Get In Touch</span>
          <h1 className="text-3xl sm:text-4xl font-heading font-bold text-white mt-2">Contact Us</h1>
          <p className="text-slate-400 text-sm mt-3 font-light">
            Fill out your inquiry details below and a principal consultant will reach out within 24 hours.
          </p>
        </div>
        <Suspense>
          <ContactForm />
        </Suspense>
      </main>
      <SiteFooter />
    </>
  );
}
