import type { Metadata } from "next";

import { LegalPage } from "@/components/legal/LegalPage";
import { TransitionLink } from "@/components/motion/TransitionLink";

export const metadata: Metadata = {
  title: "Security",
  description: "How DocuTrust AI keeps each workspace separate, who can see what, and what is not done yet.",
};

const sections = [
  { id: "separation", label: "Workspace separation" },
  { id: "access", label: "Who can see what" },
  { id: "accounts", label: "Accounts and sessions" },
  { id: "audit", label: "The audit log" },
  { id: "models", label: "Where questions go" },
  { id: "not-yet", label: "What is not done yet" },
];

export default function SecurityPage() {
  return (
    <LegalPage
      title="Security"
      effective="30 November 2026"
      dateLabel="Updated"
      sections={sections}
      intro="This page says plainly what DocuTrust AI does to protect your documents, and what it does not do yet."
    >
      <h2 id="separation">Workspace separation</h2>
      <p>Every record belongs to one workspace. Each request is filtered to the signed-in person&apos;s workspace before anything else happens, and our automated tests check that one workspace cannot open another&apos;s documents, chats or rooms.</p>
      <h2 id="access">Who can see what</h2>
      <p>Documents are open to the whole workspace, a department, or named people. When someone asks a question, the search only looks at passages from files they may open, before any ranking. An answer can only cite a file the person could open themselves. If nothing permitted matches, the assistant says so instead of guessing.</p>
      <h2 id="accounts">Accounts and sessions</h2>
      <ul>
        <li>Passwords are hashed and must be at least 10 characters. Common passwords are refused.</li>
        <li>Sign-in is rate limited, and a wrong email and a wrong password give the same message.</li>
        <li>Sessions use short-lived cookies that scripts cannot read. Refresh tokens are stored hashed and rotate on use, and reusing an old one ends the whole session.</li>
        <li>People join only by a single-use invitation or an account an administrator creates. Deactivating someone takes effect immediately.</li>
      </ul>
      <h2 id="audit">The audit log</h2>
      <p>Uploads, questions, role changes and sign-ins are written to a hash chain. Each entry includes the hash of the one before it, so changing or deleting an entry breaks the chain. Owners and Admins can verify the chain and export it as CSV.</p>
      <h2 id="models">Where questions go</h2>
      <p>The Local model runs on the workspace server, so nothing leaves it. Gemini and Hosted models are cloud services: your question and the passages found for it are sent to them. The workspace asks you to confirm before switching to one. Provider keys live on the server and never reach the browser. See the <TransitionLink href="/privacy#cloud">privacy policy</TransitionLink>.</p>
      <h2 id="not-yet">What is not done yet</h2>
      <ul>
        <li>No email verification at sign-up and no two-factor sign-in</li>
        <li>No independent security audit. Use test documents until your team has reviewed it.</li>
        <li>The audit chain shows edits but is not anchored outside the server</li>
      </ul>
    </LegalPage>
  );
}
