import { Suspense } from "react";

import { DocumentsView } from "@/components/workspace/documents/DocumentsView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata = { title: "Documents" };

export default function DocumentsPage() {
  return (
    <Suspense fallback={null}>
      <DocumentsView />
    </Suspense>
  );
}
