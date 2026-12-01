import type { Metadata } from "next";

import { OrgOnly } from "@/components/workspace/OrgOnly";
import { DirectoryView } from "@/components/workspace/people/DirectoryView";

export const metadata: Metadata = { title: "People and roles" };

export default function PeoplePage() {
  return <OrgOnly><DirectoryView /></OrgOnly>;
}
