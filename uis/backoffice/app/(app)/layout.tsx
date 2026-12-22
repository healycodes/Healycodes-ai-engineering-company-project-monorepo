import { RequireAuth } from "@/components/auth/SessionProvider";
import { Sidebar } from "@/components/layout/Sidebar";

/** Every view in this group needs a session: no token → /login. */
export default function InternalLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <RequireAuth>
      <div className="min-h-screen lg:pl-64">
        <Sidebar />
        <main className="px-4 py-8 sm:px-8 lg:px-10 max-w-7xl">{children}</main>
      </div>
    </RequireAuth>
  );
}
