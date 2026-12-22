import { RedirectIfSignedIn } from "@/components/auth/RedirectIfSignedIn";

export default function AuthLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <RedirectIfSignedIn />
      {children}
    </>
  );
}
