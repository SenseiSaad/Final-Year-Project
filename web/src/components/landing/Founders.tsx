"use client";

import { useLanguage } from "@/lib/i18n";

import { SectionHead } from "./SectionHead";

const founders = [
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

export function Founders() {
  const { t } = useLanguage();
  return (
    <section id="founders" aria-labelledby="founders-title" className="border-t border-line py-28 md:py-36">
      <div className="container-page">
        <SectionHead id="founders-title" title="Built by three founders" lead="A small team that wants private document answers to be something a company can check, not just trust." />
        <ul className="mt-16 divide-y divide-line border-y border-line">
          {founders.map((person) => (
            <li key={person.name} data-reveal className="grid items-baseline gap-3 py-8 md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_minmax(0,1.4fr)] md:gap-10">
              <h3 className="font-serif text-[28px] leading-[1.15] tracking-[-0.015em] md:text-[34px]">{person.name}</h3>
              <p className="text-[15px] font-medium">{t(person.role)}</p>
              <p className="text-[15px] leading-[26px] text-ink-2">{t(person.focus)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
