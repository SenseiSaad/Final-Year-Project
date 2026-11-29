import type { Metadata } from "next";

import { ChangePasswordForm } from "@/components/auth/AuthForms";

export const metadata: Metadata = { title: "Change password" };

export default function Page() {
  return <ChangePasswordForm />;
}
