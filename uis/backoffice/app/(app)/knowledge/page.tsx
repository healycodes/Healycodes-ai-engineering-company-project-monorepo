import type { Metadata } from "next";
import { SalesAssistant } from "@/components/knowledge/SalesAssistant";

export const metadata: Metadata = { title: "Sales assistant" };

export default function KnowledgePage() {
  return <SalesAssistant />;
}
