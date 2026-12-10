/* The people shown on the Founders page. The photos in web/public/founders/ are drawn placeholders: to use a real
   photo, put it in that folder and set `photo` to its file name (for example "saad.jpg"). Portrait images about
   600 by 750 pixels work best. */
export type Founder = {
  /** Short id used to link areas of work to a person */
  id: string;
  name: string;
  role: string;
  focus: string;
  photo?: string;
  /** A longer introduction */
  bio?: string;
  links?: { label: string; href: string }[];
};

export const founders: Founder[] = [
  {
    id: "saad",
    name: "Saad Waseem",
    role: "Founder and lead developer",
    focus: "Builds the product end to end: the Django backend, the retrieval and answer pipeline, the audit chain and this interface.",
    photo: "saad-waseem.svg",
    bio: "Started DocuTrust after watching teams paste private files into public chat tools to get a quick answer. Writes most of the code and keeps the rule that every answer must point to the passage it came from.",
  },
  {
    id: "akmal",
    name: "M Akmal",
    role: "Co-founder, product and design",
    focus: "Decides what the workspace does and how it feels. Owns the screens, the wording and the walk-throughs people see first.",
    photo: "m-akmal.svg",
    bio: "Tests every screen with the people who will use it: office staff who need a leave form, a policy answer or a meeting booked without learning a new tool.",
  },
  {
    id: "talha",
    name: "M Talha",
    role: "Co-founder, security and operations",
    focus: "Owns roles and access rules, the audit trail, deployment and the checks that keep the demo and later teams safe.",
    photo: "m-talha.svg",
    bio: "Treats every new feature as a question about who may see what. Runs the isolation tests, the deployment pipeline and the alarms that say when something is wrong.",
  },
];

/* Who owns which part of the product. Shown as a list; hovering a row shows its owner. */
export const ownership: { area: string; owner: Founder["id"] }[] = [
  { area: "Document search and cited answers", owner: "saad" },
  { area: "AI model routing and safety checks", owner: "saad" },
  { area: "Forms, letters and Word downloads", owner: "saad" },
  { area: "Workspace screens and wording", owner: "akmal" },
  { area: "Team chat and the AI helper in rooms", owner: "akmal" },
  { area: "Onboarding, pricing and this website", owner: "akmal" },
  { area: "Roles, permissions and the reporting line", owner: "talha" },
  { area: "The tamper-evident audit log", owner: "talha" },
  { area: "Deployment on Vercel and AWS", owner: "talha" },
  { area: "Tests, evaluation and alarms", owner: "talha" },
];
