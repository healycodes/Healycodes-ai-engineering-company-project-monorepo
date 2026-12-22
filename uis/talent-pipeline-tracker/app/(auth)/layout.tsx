import { RedirectIfSignedIn } from "@/components/auth/RedirectIfSignedIn";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <RedirectIfSignedIn />
      {children}
    </>
  );
}
