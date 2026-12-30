import { InventoryTabs } from "@/components/inventory/shared";

/** The login check comes from the parent layout, app/(app)/layout.tsx. */
export default function InventoryLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <InventoryTabs />
      {children}
    </>
  );
}
