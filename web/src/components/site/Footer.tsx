"use client";

import { TransitionLink } from "@/components/motion/TransitionLink";
import { useLanguage } from "@/lib/i18n";

import { Logo } from "./Logo";

const product = [
  { href: "/#how", label: "How it works" },
  { href: "/#product", label: "Product" },
  { href: "/security", label: "Security" },
  { href: "/founders", label: "Founders" },
  { href: "/pricing", label: "Pricing" },
];
const legal = [
  { href: "/status", label: "Status" },
  { href: "/changelog", label: "Changelog" },
  { href: "/contact", label: "Contact" },
  { href: "/privacy", label: "Privacy policy" },
  { href: "/terms", label: "Terms of service" },
  { href: "/login", label: "Sign in" },
];

export function Footer() {
  const { t } = useLanguage();
  return (
    <footer className="border-t border-line">
      <div className="container-page grid gap-12 py-16 md:grid-cols-[1fr_auto_auto] md:gap-24">
        <div className="space-y-4">
          <Logo />
          <p className="font-serif text-[24px] leading-tight text-ink-2">{t("Every answer has a source")}</p>
          <a
            href="https://github.com/SenseiSaad/Final-Year-Project"
            target="_blank"
            rel="noreferrer"
            className="inline-block text-[14px] text-ink-2 underline underline-offset-[3px] transition-colors hover:text-ink"
          >
            {t("Source on GitHub")}
          </a>
        </div>
        {[product, legal].map((group, i) => (
          <ul key={i} className="grid content-start gap-3">
            {group.map((link) => (
              <li key={link.href}>
                <TransitionLink href={link.href} className="text-[14px] text-ink-2 transition-colors hover:text-ink">
                  {t(link.label)}
                </TransitionLink>
              </li>
            ))}
          </ul>
        ))}
      </div>
      <div className="container-page flex flex-col gap-2 border-t border-line py-6 text-[13px] text-ink-3 sm:flex-row sm:justify-between">
        <p>© 2026 DocuTrust AI</p>
        <p>{t("Pre-release software in active development")}</p>
      </div>
    </footer>
  );
}
