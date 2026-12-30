import type { Metadata } from "next";
import { OrderHistory } from "@/components/inventory/OrderHistory";
import { PageHeader } from "@/components/layout/PageHeader";

export const metadata: Metadata = { title: "Order history" };

export default function OrdersPage() {
  return (
    <>
      <PageHeader title="Order history" description="Every asset entry and exit, newest first, and who registered it." />
      <OrderHistory />
    </>
  );
}
