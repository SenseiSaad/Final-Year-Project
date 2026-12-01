import type { Metadata } from "next";

import { Fact, LegalPage } from "@/components/legal/LegalPage";
import { CreateAccountLink } from "@/components/site/CreateAccountLink";
import { legal } from "@/lib/facts";

export const metadata: Metadata = {
  title: "Contact",
  description: "How to reach the DocuTrust AI team.",
};

const sections = [
  { id: "email", label: "Email" },
  { id: "access", label: "Early access" },
  { id: "security", label: "Security reports" },
  { id: "reply", label: "When to expect a reply" },
];

export default function ContactPage() {
  const email = legal.contactEmail;
  return (
    <LegalPage
      title="Contact"
      effective="30 November 2026"
      dateLabel="Updated"
      sections={sections}
      intro="The quickest way to reach us is by email. We read every message ourselves."
    >
      <h2 id="email">Email</h2>
      <p>{email ? <a href={`mailto:${email}`}>{email}</a> : <Fact value="" label="Contact email" />}</p>
      <p>Tell us who you are, what your team does and what you need. If it is a problem, say what you did and what you expected.</p>
      <h2 id="access">Accounts</h2>
      <p>Anyone can create a workspace, for just themselves or for an organization. It takes a minute.</p>
      <p><CreateAccountLink /></p>
      <h2 id="security">Security reports</h2>
      <p>If you think you have found a security problem, email us with the details and do not post it publicly. Please do not test against other people&apos;s workspaces or data. We will acknowledge your report and tell you what we find.</p>
      <h2 id="reply">When to expect a reply</h2>
      <p>We are a small team. Most messages get a reply within two working days.</p>
    </LegalPage>
  );
}
