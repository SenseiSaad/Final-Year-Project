/* The people shown on the Founders page. To add a photo, put the image in web/public/founders/ and set `photo`
   to its file name (for example "saad.jpg"). Square images around 600 by 600 pixels work best. */
export type Founder = {
  name: string;
  role: string;
  focus: string;
  photo?: string;
  /** A longer introduction. Leave empty until you have one. */
  bio?: string;
  links?: { label: string; href: string }[];
};

export const founders: Founder[] = [
  {
    name: "Saad Waseem",
    role: "Founder and lead developer",
    focus: "Builds the product end to end: the Django backend, the retrieval and answer pipeline, the audit chain and this interface.",
  },
  {
    name: "M Akmal",
    role: "Co-founder, product and design",
    focus: "Decides what the workspace does and how it feels. Owns the screens, the wording and the walk-throughs people see first.",
  },
  {
    name: "M Talha",
    role: "Co-founder, security and operations",
    focus: "Owns roles and access rules, the audit trail, deployment and the checks that keep the demo and later teams safe.",
  },
];
