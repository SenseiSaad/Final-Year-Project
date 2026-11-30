import type { Metadata } from "next";

import { SharedWithMe } from "@/components/workspace/shared/SharedWithMe";

export const metadata: Metadata = { title: "Shared with me" };

export default function SharedPage() {
  return <SharedWithMe />;
}
