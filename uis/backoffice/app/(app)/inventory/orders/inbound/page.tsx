import type { Metadata } from "next";
import { EntryForm } from "@/components/inventory/EntryForm";
import { PageHeader } from "@/components/layout/PageHeader";

export const metadata: Metadata = { title: "Register entry" };

export default async function RegisterEntryPage({ searchParams }: { searchParams: Promise<{ asset?: string | string[] }> }) {
  const { asset } = await searchParams;
  const initialAssetId = typeof asset === "string" ? asset : "";
  return (
    <>
      <PageHeader title="Register entry" description="A purchase or delivery received from a supplier. It adds to the asset's stock." />
      <EntryForm key={initialAssetId} initialAssetId={initialAssetId} />
    </>
  );
}
