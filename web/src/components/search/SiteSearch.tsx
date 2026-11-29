"use client";

import { CircleHelp, FileText, Gauge, Scale, ShieldCheck } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { useTransitionRouter } from "@/components/motion/TransitionProvider";
import { useLanguage } from "@/lib/i18n";
import { FAQ, FAQ_UR } from "@/lib/faq";

import { CommandPalette, type PaletteItem } from "./CommandPalette";

const SearchContext = createContext<{ openSearch: () => void } | null>(null);

export function useSiteSearch() {
  const value = useContext(SearchContext);
  if (!value) throw new Error("useSiteSearch must be used inside SiteSearchProvider");
  return value;
}

/* Search for the public site: pages and every FAQ question. */
export function SiteSearchProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const { go } = useTransitionRouter();
  const { lang, t } = useLanguage();

  const openSearch = useCallback(() => setOpen(true), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const typing = (event.target as HTMLElement)?.closest?.("input, textarea, select, [contenteditable]");
      if ((event.key === "k" && (event.metaKey || event.ctrlKey)) || (event.key === "/" && !typing)) {
        event.preventDefault();
        setOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const items = useMemo<PaletteItem[]>(() => {
    // The menu already exposes the landing sections, so search leads with the pages and deeper content.
    const faq = lang === "ur" ? FAQ_UR : FAQ;
    return [
      { id: "privacy", label: t("Privacy policy"), icon: FileText, keywords: "data cookies personal gdpr", perform: () => go("/privacy") },
      { id: "terms", label: t("Terms of service"), icon: Scale, keywords: "tos legal agreement", perform: () => go("/terms") },
      { id: "security", label: t("Data security"), icon: ShieldCheck, keywords: "security encryption breach data protection", perform: () => go("/privacy#security") },
      { id: "roles", label: t("Roles and access"), icon: Gauge, keywords: "employee manager administrator department permissions", perform: () => go("/#roles") },
      ...faq.map((entry, i) => ({
        id: `faq-${i}`,
        label: entry.q,
        icon: CircleHelp,
        perform: () => {
          go("/#faq");
          window.setTimeout(() => window.dispatchEvent(new CustomEvent("faq:open", { detail: i })), 700);
        },
      })),
    ].filter((item, index, all) => all.findIndex((other) => other.label === item.label) === index);
  }, [go, lang, t]);

  const value = useMemo(() => ({ openSearch }), [openSearch]);

  return (
    <SearchContext.Provider value={value}>
      {children}
      <CommandPalette open={open} onClose={() => setOpen(false)} items={items} placeholder={t("Search pages and questions")} />
    </SearchContext.Provider>
  );
}
