"use client";

import { TransitionLink } from "@/components/motion/TransitionLink";
import { useLanguage } from "@/lib/i18n";

import { Logo } from "./Logo";

const groups = [
  {
    title: "Product",
    links: [
      { href: "/#how", label: "How it works" },
      { href: "/#capabilities", label: "Why it matters" },
      { href: "/#architecture", label: "How a question is answered" },
      { href: "/#research", label: "Research" },
      { href: "/pricing", label: "Pricing" },
    ],
  },
  {
    title: "Company",
    links: [
      { href: "/founders", label: "Founders" },
      { href: "/contact", label: "Contact" },
      { href: "/changelog", label: "Changelog" },
      { href: "/status", label: "Status" },
    ],
  },
  {
    title: "Trust",
    links: [
      { href: "/security", label: "Security" },
      { href: "/privacy", label: "Privacy policy" },
      { href: "/terms", label: "Terms of service" },
      { href: "/login", label: "Sign in" },
    ],
  },
];

export function Footer() {
  const { t } = useLanguage();
  return (
    <footer className="relative isolate overflow-hidden border-t border-line bg-deep">
      <div className="container-page grid gap-12 py-16 lg:grid-cols-[minmax(0,1.3fr)_repeat(3,minmax(0,0.6fr))] lg:gap-10">
        <div className="max-w-[26rem] space-y-5">
          <Logo />
          <p className="font-serif text-[26px] leading-tight text-ink">{t("Every answer has a source")}</p>
          <p className="text-[14px] leading-[23px] text-ink-2">
            {t("A multi-tenant workplace assistant with bilingual retrieval, request automation, QR attendance and a tamper-evident audit log.")}
          </p>
          <a
            href="https://github.com/SenseiSaad/Final-Year-Project"
            target="_blank"
            rel="noreferrer"
            className="inline-block text-[14px] text-ink-2 underline decoration-line-strong underline-offset-[3px] transition-colors hover:text-ink hover:decoration-ink"
          >
            {t("Source on GitHub")}
          </a>
        </div>
        {groups.map((group) => (
          <div key={group.title}>
            <p className="text-[13px] font-medium text-ink">{t(group.title)}</p>
            <ul className="mt-4 grid content-start gap-3">
              {group.links.map((link) => (
                <li key={link.href}>
                  <TransitionLink href={link.href} className="text-[14px] text-ink-2 transition-colors hover:text-ink">
                    {t(link.label)}
                  </TransitionLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <p aria-hidden="true" className="display text-metal pointer-events-none select-none whitespace-nowrap px-4 text-center text-[19vw] leading-[0.8] opacity-25 lg:text-[16vw]">
        DocuTrust AI
      </p>
      <div className="container-page flex flex-col gap-2 border-t border-line py-6 text-[13px] text-ink-3 sm:flex-row sm:justify-between">
        <p>© 2026 DocuTrust AI</p>
        <p>{t("Pre-release software in active development")}</p>
      </div>
    </footer>
  );
}
