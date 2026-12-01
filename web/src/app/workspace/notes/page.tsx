import type { Metadata } from "next";
import { Suspense } from "react";

import { NotesView } from "@/components/workspace/notes/NotesView";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export const metadata: Metadata = { title: "Notes" };

export default function NotesPage() {
  return (
    <Suspense>
      <NotesView />
    </Suspense>
  );
}
