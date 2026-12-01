import type { Metadata } from "next";
import { Suspense } from "react";

import { FormsView } from "@/components/workspace/forms/FormsView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Forms and letters" };

export default function FormsPage() {
  return (
    <Suspense>
      <FormsView />
    </Suspense>
  );
}
