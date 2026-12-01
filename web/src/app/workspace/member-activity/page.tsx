import { redirect } from "next/navigation";

// Waits for the sign-in check (Gate in Shell.tsx), so it cannot render instantly. See workspace/layout.tsx.
export const instant = false;

export default function MemberActivityPage() {
  redirect("/workspace/audit");
}
