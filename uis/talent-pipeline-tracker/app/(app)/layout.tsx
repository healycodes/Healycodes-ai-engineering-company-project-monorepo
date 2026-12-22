import { RequireAuth } from "@/components/auth/RequireAuth";
import { AppHeader } from "@/components/layout/AppHeader";

/** Every tracker view needs a session: no token → /login. */
export default function TrackerLayout({ children }: LayoutProps<"/">) {
  return (
    <RequireAuth>
      <AppHeader />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-8">{children}</main>
      <footer className="border-t border-slate-200 py-4 text-center text-xs text-slate-500">
        Nexova Solutions · Talent Selection Operations · Internal use only
      </footer>
    </RequireAuth>
  );
}
