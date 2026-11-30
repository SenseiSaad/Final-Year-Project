import type { Metadata } from "next";

import { LegalPage } from "@/components/legal/LegalPage";
import { StatusCheck } from "@/components/site/StatusCheck";

export const metadata: Metadata = {
  title: "Status",
  description: "Whether the DocuTrust AI service is reachable right now.",
};

const sections = [
  { id: "now", label: "Right now" },
  { id: "about", label: "About this check" },
];

export default function StatusPage() {
  return (
    <LegalPage
      title="Status"
      effective="30 November 2026"
      dateLabel="Updated"
      sections={sections}
      intro="This page asks the service whether it is running, each time you open it."
    >
      <h2 id="now">Right now</h2>
      <StatusCheck />
      <h2 id="about">About this check</h2>
      <p>The check runs in your browser against the workspace service. If it reports that the service cannot be reached, it may be down or your connection may be the problem. We do not keep a history of past outages yet.</p>
    </LegalPage>
  );
}
