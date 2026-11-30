/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";

import { ScrollReveal } from "@/components/motion/ScrollReveal";
import { founders } from "@/lib/founders";

export const metadata: Metadata = {
  title: "Founders",
  description: "The small team building DocuTrust AI.",
};

function initials(name: string) {
  return name.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
}

export default function FoundersPage() {
  return (
    <article className="container-page pb-24 pt-16 md:pb-32 md:pt-24">
      <header className="max-w-[44rem] border-b border-line pb-10">
        <h1 data-split className="display text-[44px] sm:text-[64px]">
          Built by three founders
        </h1>
        <p data-reveal className="mt-6 text-[18px] leading-[30px] text-ink-2">
          A small team that wants private document answers to be something a company can check, not just trust.
        </p>
      </header>
      <ul className="divide-y divide-line">
        {founders.map((person) => (
          <li key={person.name} data-reveal className="grid gap-6 py-10 md:grid-cols-[200px_minmax(0,1fr)] md:gap-12">
            {person.photo ? (
              <img src={`/founders/${person.photo}`} alt={`${person.name}`} width={400} height={400} className="aspect-square w-full max-w-[200px] rounded-[16px] border border-line object-cover" />
            ) : (
              <div aria-hidden="true" className="grid aspect-square w-full max-w-[200px] place-items-center rounded-[16px] border border-line bg-surface font-serif text-[48px] text-ink-3">
                {initials(person.name)}
              </div>
            )}
            <div className="min-w-0">
              <h2 className="font-serif text-[32px] leading-[1.15] tracking-[-0.015em] md:text-[40px]">{person.name}</h2>
              <p className="mt-2 text-[15px] font-medium">{person.role}</p>
              <p className="mt-4 max-w-[40rem] text-[16px] leading-[28px] text-ink-2">{person.focus}</p>
              {person.bio && <p className="mt-4 max-w-[40rem] text-[16px] leading-[28px] text-ink-2">{person.bio}</p>}
              {person.links && person.links.length > 0 && (
                <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-[14px]">
                  {person.links.map((link) => (
                    <li key={link.href}>
                      <a href={link.href} target="_blank" rel="noreferrer" className="text-ink-2 underline underline-offset-[3px] transition-colors hover:text-ink">
                        {link.label}
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        ))}
      </ul>
      <ScrollReveal />
    </article>
  );
}
