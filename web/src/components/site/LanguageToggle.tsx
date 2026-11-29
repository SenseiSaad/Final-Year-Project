"use client";

import { Languages } from "lucide-react";
import { usePathname } from "next/navigation";
import { useRef } from "react";

import { cn } from "@/lib/cn";
import { useLanguage } from "@/lib/i18n";

/* Flips the public site between English and Roman Urdu with the theme-switch wave. */
export function LanguageToggle({ className }: { className?: string }) {
  const { lang, t, toggle } = useLanguage();
  const pathname = usePathname();
  const button = useRef<HTMLButtonElement>(null);

  if (pathname !== "/") return null;

  function onClick() {
    const rect = button.current?.getBoundingClientRect();
    toggle(rect ? { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 } : undefined);
  }

  return (
    <button
      ref={button}
      type="button"
      onClick={onClick}
      aria-label={lang === "en" ? t("Switch to Roman Urdu") : t("Switch to English")}
      title={lang === "en" ? t("Switch to Roman Urdu") : t("Switch to English")}
      className={cn(
        "inline-flex h-10 items-center gap-1.5 rounded-[10px] px-2.5 text-[12px] font-medium tracking-[0.02em] text-ink-2 transition-colors duration-150 hover:bg-hover hover:text-ink",
        className,
      )}
    >
      <Languages className="size-[17px]" strokeWidth={1.5} />
      <span aria-hidden="true">{lang === "en" ? "EN" : "UR"}</span>
    </button>
  );
}
