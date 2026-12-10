"use client";

import { useCountUp, useInView } from "@/components/motion/useInView";
import { useReducedMotion } from "@/components/motion/useReducedMotion";
import type { Facts } from "@/lib/facts";
import { useLanguage } from "@/lib/i18n";

/* The retrieval and safety settings the running system uses, read from config.toml at build time */
export function FactsBand({ facts }: { facts: Facts }) {
  const [ref, seen] = useInView<HTMLDListElement>();
  const reduced = useReducedMotion();
  const { t } = useLanguage();
  const items = [
    { value: facts.meaningWeight * 100, suffix: ` / ${Math.round(facts.keywordWeight * 100)}`, label: "Vector and BM25 keyword weighting" },
    { value: facts.topK, prefix: "Top ", label: "Passages sent to the model per question" },
    { value: facts.maxFileMb, suffix: " MB", label: "Largest file accepted, scans included" },
    { value: facts.maxFailedLogins, suffix: " tries", label: `Before a ${facts.lockoutMinutes} minute sign-in lockout` },
  ];
  return (
    <section aria-label={t("System settings")} className="relative border-y border-line bg-deep">
      <dl ref={ref} className="container-page grid grid-cols-2 lg:grid-cols-4">
        {items.map((item, i) => (
          <Fact key={item.label} {...item} run={seen} reduced={reduced} index={i} label={t(item.label)} />
        ))}
      </dl>
    </section>
  );
}

function Fact({ value, prefix = "", suffix = "", label, run, reduced, index }: { value: number; prefix?: string; suffix?: string; label: string; run: boolean; reduced: boolean; index: number }) {
  const shown = useCountUp(value, run, reduced, 1200 + index * 150);
  return (
    <div className="border-line px-2 py-10 odd:border-r lg:border-r lg:px-8 lg:last:border-r-0 [&:nth-child(-n+2)]:border-b lg:[&:nth-child(-n+2)]:border-b-0">
      <dt className="sr-only">{label}</dt>
      <dd className="text-metal font-serif text-[40px] leading-none tabular-nums md:text-[52px]">
        {prefix}
        {Math.round(shown)}
        {suffix}
      </dd>
      <dd className="mt-3 max-w-[14rem] text-[13px] leading-[20px] text-ink-2">{label}</dd>
    </div>
  );
}
