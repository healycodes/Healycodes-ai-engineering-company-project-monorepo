import type { Metadata } from "next";
import { PageHeader } from "@/components/layout/PageHeader";
import { SupplierDirectory } from "@/components/suppliers/SupplierDirectory";

export const metadata: Metadata = { title: "Supplier directory" };

export default function SuppliersPage() {
  return (
    <>
      <PageHeader
        title="Supplier directory"
        description="The official list of Nexova's external services, kept in one place instead of a shared spreadsheet. Filter by country or category, register suppliers, update monthly rates and suspend or reactivate contracts."
      />
      <SupplierDirectory />
    </>
  );
}
