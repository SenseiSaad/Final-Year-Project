import type { Metadata } from "next";

import { Fact, LegalPage } from "@/components/legal/LegalPage";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { legal } from "@/lib/facts";

export const metadata: Metadata = {
  title: "Privacy policy",
  description: "How the DocuTrust AI website and workspace handle personal data.",
};

const sections = [
  { id: "who", label: "Who we are" },
  { id: "website", label: "What this website collects" },
  { id: "use", label: "How we use it" },
  { id: "keep", label: "How long we keep it" },
  { id: "security", label: "Security" },
  { id: "workspace", label: "Documents in a workspace" },
  { id: "cloud", label: "Optional cloud chat" },
  { id: "rights", label: "Your rights" },
  { id: "changes", label: "Changes" },
  { id: "contact", label: "Contact" },
];

export default function PrivacyPage() {
  const email = <Fact value={legal.contactEmail} label="Contact email" />;
  const operator = <Fact value={legal.operatorName} label="Operator name" />;

  return (
    <LegalPage
      title="Privacy policy"
      effective={legal.effectiveDate}
      sections={sections}
      intro="This policy explains what personal data the DocuTrust AI website collects, why we collect it, and what happens to the documents you put into a DocuTrust workspace."
    >
      <h2 id="who">Who we are</h2>
      <p>
        This website and the DocuTrust AI software are run by {operator}. In this policy “we” and “us” mean the
        operator. You can reach us at {email}.
      </p>

      <h2 id="website">What this website collects</h2>
      <p>
        This website is hosted by Vercel. Vercel receives and logs requests made to the site, including IP addresses,
        as part of running it. The early-access form is handled by the DocuTrust Django server, which in this demo runs
        on the same machine as the workspace.
      </p>
      <h3>When you request early access</h3>
      <p>
        The request form asks for your full name, work email, organisation, team size, the plan you are interested in
        and an optional note. We store these details in the DocuTrust database on the Django application server that
        runs the request form. In this demo that server is the same machine that runs the workspace; if it moves to a
        hosted provider, we will name the host and region here before public use. We do not send the details to any
        mailing, analytics or advertising service.
      </p>
      <h3>Cookies and browser storage</h3>
      <ul>
        <li>
          <strong>theme</strong>: your light or dark choice, kept in your browser&apos;s local storage. It is never sent
          to us.
        </li>
        <li>
          <strong>announce</strong>: remembers that you closed the announcement bar, also in local storage and also
          never sent to us.
        </li>
        <li>
          <strong>Administrator session</strong>: only people who sign in to the admin area receive a session cookie
          and a security cookie that protects their forms.
        </li>
      </ul>
      <p>
        Visitors to the public site receive no cookies from us. We do not use analytics, advertising, tracking pixels
        or social media plugins. Fonts, scripts and icons are served with the site rather than loaded from a
        third-party CDN.
      </p>
      <h3>Server logs</h3>
      <p>
        Our host and application server may record the IP address, time and page of each request for troubleshooting
        and security. We keep our own server logs for up to 30 days. Vercel keeps its own request logs under its
        privacy policy. Logs are not combined with form data or used to profile visitors.
      </p>

      <h2 id="use">How we use your information</h2>
      <ul>
        <li>To reply to your early-access request and arrange a pilot.</li>
        <li>To understand which kinds of teams need DocuTrust, using the team size and plan fields.</li>
        <li>To run the website and keep it secure, including through Vercel and the application server.</li>
      </ul>
      <p>
        We do not sell, rent or share your details, and we do not add you to a newsletter. We handle form data because
        you asked us to contact you. We keep logs because we have a legitimate interest in keeping the service safe.
      </p>

      <h2 id="keep">How long we keep it</h2>
      <p>
        We keep an early-access request for up to 12 months after our last contact with you, then delete it. Server
        logs are kept for up to 30 days. You can ask us to delete your request sooner at any time.
      </p>

      <h2 id="security">Security</h2>
      <p>
        Access to early-access requests and to the admin area is limited to the operator. Traffic between your browser
        and this site is encrypted with HTTPS. The admin area requires a sign-in and protects forms with a security
        cookie.
      </p>
      <p>
        If a breach affects your personal data, we will tell you without undue delay, explain what happened and what
        you can do about it.
      </p>

      <h2 id="workspace">Documents in a DocuTrust workspace</h2>
      <p>
        The DocuTrust workspace runs on a computer chosen by the organisation that installs it. Uploaded documents, the
        search index, questions, answers and the activity ledger are stored in a local database on that computer. By
        default none of it is sent to us or to any other service. The workspace software sends no usage data, crash
        reports or telemetry to us.
      </p>
      <p>
        The demo on this website runs the same workspace on the server that serves the site, so the sample documents
        and demo accounts live there. A self-installed copy keeps all of it on the organisation&apos;s own computer.
      </p>
      <p>
        For workspace data, the organisation that installs the workspace is the controller. It decides who has
        accounts, which documents are uploaded and how long they are kept, and it is responsible for that data. We
        receive workspace data only if the organisation sends it to us for support, and we use it only to answer that
        request. Questions about workspace data should go to that organisation&apos;s administrator.
      </p>
      <p>
        The activity ledger records who uploaded, shared, asked or changed what, and when. It exists so the
        organisation can check its own records, and it is designed so that changes are detectable.
      </p>

      <h2 id="cloud">Cloud models and the beta</h2>
      <p>
        The hosted beta uses Google Gemini for every AI job: answering questions about documents, drafting forms and
        letters, and reading team rooms where someone switched the AI assistant on. For a document question, the
        question and the passages found for it are sent to Google to write the answer. For a room with the assistant
        on, recent messages from that room are sent as they arrive, so it can book meetings people agree on and
        answer when someone types @assistant. Do not use real confidential data during the beta.
      </p>
      <p>
        Every send is recorded in the activity ledger with the task, the provider and the length, never the text. An
        administrator can turn cloud models off for the whole workspace, or choose privacy first. Google&apos;s own
        terms apply to what it receives, and free API tiers may use submitted data to improve Google&apos;s models, so
        administrators should use a paid tier. Messages that contain a password, key or card number are blocked before
        they are saved or sent.
      </p>
      <p>
        Organisations that run the software themselves can use private mode, where questions about stored documents
        are answered only by a model on their own server and nothing from a document is sent to a cloud provider.
        Search indexing always stays on the server that runs the software.
      </p>

      <h2 id="rights">Your rights</h2>
      <p>
        You can ask us for a copy of the personal data we hold about you, ask us to correct it, or ask us to delete it.
        You can also object to how we use it. Email us at {email} and we will reply within 30 days. If you are not
        satisfied, you may complain to the data protection authority in your country.
      </p>
      <p>This website is not directed at anyone under 18, and we do not knowingly collect their data.</p>

      <h2 id="changes">Changes to this policy</h2>
      <p>
        If we change how we handle personal data, we will update this page and its effective date. If a change affects
        data we already hold, we will tell the people concerned before it applies.
      </p>

      <h2 id="contact">Contact</h2>
      <p>
        {operator}
        <br />
        {email}
        <br />
        <Fact value={legal.country} label="Country" />
      </p>
      <p>
        How you may use the website and the software is set out in our{" "}
        <TransitionLink href="/terms">Terms of service</TransitionLink>.
      </p>
    </LegalPage>
  );
}
