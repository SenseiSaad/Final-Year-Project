import type { Metadata } from "next";

import { LegalPage } from "@/components/legal/LegalPage";
import { OpenEarlyAccess } from "@/components/site/OpenEarlyAccess";

export const metadata: Metadata = {
  title: "Pricing",
  description: "DocuTrust AI is free during early access. What is included and what the limits are.",
};

const sections = [
  { id: "now", label: "Free during early access" },
  { id: "included", label: "What is included" },
  { id: "limits", label: "Limits" },
  { id: "later", label: "After early access" },
];

export default function PricingPage() {
  return (
    <LegalPage
      title="Pricing"
      effective="30 November 2026"
      dateLabel="Updated"
      sections={sections}
      intro="DocuTrust AI is free while it is in early access. There are no paid plans yet and we do not take payment details."
    >
      <h2 id="now">Free during early access</h2>
      <p>Every workspace gets the full product at no cost. Early access is open to a small group of teams so that we can fix problems before we charge for anything.</p>
      <p><OpenEarlyAccess /></p>
      <h2 id="included">What is included</h2>
      <ul>
        <li>Cited answers from your own documents, in English or Roman Urdu</li>
        <li>Roles, departments and per-document access rules</li>
        <li>A tamper-evident audit log you can verify and export</li>
        <li>Team rooms, announcements, notes, forms and letters, and attendance</li>
        <li>A usage page for Owners and Admins</li>
      </ul>
      <h2 id="limits">Limits</h2>
      <p>Each workspace has an allowance so that the service stays fast for everyone. The current limits are:</p>
      <ul>
        <li>50 documents</li>
        <li>500 MB of stored files</li>
        <li>200 questions per day, counted from midnight UTC</li>
      </ul>
      <p>If your team needs more, tell us what you are working on and we can raise the limits for your workspace.</p>
      <h2 id="later">After early access</h2>
      <p>We have not set prices. When paid plans exist, early-access teams will hear from us first and will not be charged without agreeing to it. Your documents stay yours either way, and you can export your data or delete your workspace at any time from the Account page.</p>
    </LegalPage>
  );
}
