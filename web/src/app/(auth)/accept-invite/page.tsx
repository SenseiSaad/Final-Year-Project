import type { Metadata } from "next";
import { Suspense } from "react";
import { AcceptInviteForm } from "@/components/auth/AuthForms";

export const metadata: Metadata = { title: "Join workspace" };

export default function Page() {
  return <Suspense><AcceptInviteForm /></Suspense>;
}
