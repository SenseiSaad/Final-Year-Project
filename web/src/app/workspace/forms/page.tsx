import type { Metadata } from "next";
import { Suspense } from "react";

import { FormsView } from "@/components/workspace/forms/FormsView";

export const metadata: Metadata = { title: "Forms and letters" };

export default function FormsPage() {
  return (
    <Suspense>
      <FormsView />
    </Suspense>
  );
}
