import type { Metadata } from "next";

import { FoundersStory } from "@/components/founders/FoundersStory";

export const metadata: Metadata = {
  title: "Founders",
  description: "The three founders building DocuTrust AI, and which part of the product each one answers for.",
};

export default function FoundersPage() {
  return <FoundersStory />;
}
