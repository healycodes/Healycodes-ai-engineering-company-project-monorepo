import type { Metadata } from "next";
import { AssetTable } from "@/components/inventory/AssetTable";
import { PageHeader } from "@/components/layout/PageHeader";

export const metadata: Metadata = { title: "Assets" };

export default function AssetsPage() {
  return (
    <>
      <PageHeader title="Assets" description="Equipment and supplies in Valencia and Miami. Stock is always entries minus exits." />
      <AssetTable />
    </>
  );
}
