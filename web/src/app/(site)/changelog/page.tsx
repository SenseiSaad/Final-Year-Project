import type { Metadata } from "next";

import { LegalPage } from "@/components/legal/LegalPage";

export const metadata: Metadata = {
  title: "Changelog",
  description: "What changed in DocuTrust AI, newest first.",
};

const entries = [
  {
    id: "nov-30",
    date: "30 November 2026",
    items: [
      "A usage page with workspace limits for documents, storage and daily questions",
      "Re-index one document or all of them, with a notice when the index is out of date",
      "Answers stream in as they are written, with thumbs up and down and the time each took",
      "Audit log filters, a date range and CSV export",
      "My activity for everyone and Member activity for Owners and Admins",
      "Organization details and Delete workspace on the Account page",
      "PowerPoint files, and images and scans through OCR when the server has it",
    ],
  },
  {
    id: "nov-29",
    date: "29 November 2026",
    items: ["Sign-up as a solo user or an organization", "Sign-in and sign-up pages redirect people who are already signed in"],
  },
];

export default function ChangelogPage() {
  return (
    <LegalPage
      title="Changelog"
      effective="30 November 2026"
      dateLabel="Updated"
      sections={entries.map((e) => ({ id: e.id, label: e.date }))}
      intro="What changed, newest first. We list changes people can see and use."
    >
      {entries.map((entry) => (
        <section key={entry.id}>
          <h2 id={entry.id}>{entry.date}</h2>
          <ul>
            {entry.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      ))}
    </LegalPage>
  );
}
