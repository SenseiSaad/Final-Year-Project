import type { Metadata } from "next";

import { AiSettings } from "@/components/workspace/ai/AiSettings";

export const metadata: Metadata = { title: "AI settings" };

export default function AiSettingsPage() {
  return <AiSettings />;
}
