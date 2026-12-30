import type { Metadata } from "next";
import { ExitForm } from "@/components/inventory/ExitForm";
import { PageHeader } from "@/components/layout/PageHeader";

export const metadata: Metadata = { title: "Register exit" };

export default async function RegisterExitPage({ searchParams }: { searchParams: Promise<{ asset?: string | string[] }> }) {
  const { asset } = await searchParams;
  const initialAssetId = typeof asset === "string" ? asset : "";
  return (
    <>
      <PageHeader title="Register exit" description="An asset given to an employee, or units consumed. It takes from the asset's stock." />
      <ExitForm key={initialAssetId} initialAssetId={initialAssetId} />
    </>
  );
}
