"use client";

import { Bot, KeyRound, Search, Send, Workflow, type LucideIcon } from "lucide-react";

import { useLanguage } from "@/lib/i18n";

import { SectionHead } from "./SectionHead";

type Step = { icon: LucideIcon; name: string; text: string };

const STEPS: Step[] = [
  { icon: Send, name: "You ask", text: "Type a question in English or Roman Urdu. The answer appears word by word." },
  { icon: KeyRound, name: "It checks who you are", text: "Your company, role and department decide which files may be used." },
  { icon: Search, name: "It finds the passages", text: "Only files you may open are searched. The 4 best passages are kept." },
  { icon: Bot, name: "The AI writes the answer", text: "It answers only from those passages, in your language, and names the files." },
  { icon: Workflow, name: "It acts and records", text: "A leave or meeting request is carried out. Every step goes into the audit log." },
];

/* What happens between pressing send and reading an answer. Five steps, shown once, in order. */
export function Architecture() {
  const { t } = useLanguage();
  return (
    <section id="architecture" aria-labelledby="architecture-title" className="relative isolate py-28 md:py-36">
      <div className="container-page">
        <SectionHead
          id="architecture-title"
          title="What happens when you press send"
          lead="Five steps, usually in a second or two. Each one is checked and recorded, so you can see why you got an answer."
        />
        <ol className="mt-16 grid gap-3 lg:grid-cols-5">
          {STEPS.map((step, i) => (
            <li key={step.name} data-reveal>
              <div className="h-full rounded-[16px] bg-surface p-5">
                <div className="flex items-center justify-between">
                  <span className="grid size-10 place-items-center rounded-[10px] bg-accent-soft text-accent">
                    <step.icon className="size-[18px]" strokeWidth={1.5} />
                  </span>
                  <span className="font-mono text-[12px] text-ink-3">0{i + 1}</span>
                </div>
                <h3 className="mt-5 text-[16px] font-medium">{t(step.name)}</h3>
                <p className="mt-2 text-[13px] leading-[21px] text-ink-2">{t(step.text)}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
