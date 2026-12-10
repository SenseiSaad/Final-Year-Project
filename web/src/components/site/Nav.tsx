"use client";

import { Menu, Search, X } from "lucide-react";
import { usePathname } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { LanguageToggle } from "@/components/site/LanguageToggle";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { useSiteSearch } from "@/components/search/SiteSearch";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { buttonStyles } from "@/components/ui/Button";
import type { SessionInfo } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";
import { cn } from "@/lib/cn";
import { apiRequest } from "@/lib/workspace-api";

import { Logo } from "./Logo";

const links = [
  { id: "how", href: "/#how", label: "How it works" },
  { id: "capabilities", href: "/#capabilities", label: "Why it matters" },
  { id: "research", href: "/#research", label: "Research" },
  { id: "security", href: "/#security", label: "Security" },
  { id: "founders", href: "/founders", label: "Founders" },
  { id: "faq", href: "/#faq", label: "FAQ" },
];

const subscribe = () => () => {};
const isMac = () => /Mac|iPhone|iPad/.test(navigator.platform);

export function Nav() {
  const pathname = usePathname();
  const { openSearch } = useSiteSearch();
  const { t } = useLanguage();
  const [scrolled, setScrolled] = useState(false);
  const [menu, setMenu] = useState(false);
  const [active, setActive] = useState<string | null>(null);
  const [session, setSession] = useState<SessionInfo | null>(null);
  const mac = useSyncExternalStore(subscribe, isMac, () => false);

  useEffect(() => {
    let live = true;
    apiRequest<SessionInfo>("/auth/me/", {})
      .then((info) => live && setSession(info))
      .catch(() => live && setSession(null));
    return () => {
      live = false;
    };
  }, [pathname]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Highlight the link of the section being read
  useEffect(() => {
    if (pathname !== "/") return;
    const visible = new Map<string, number>();
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) visible.set(entry.target.id, entry.isIntersecting ? entry.intersectionRatio : 0);
        const best = [...visible.entries()].sort((a, b) => b[1] - a[1])[0];
        setActive(best && best[1] > 0 ? best[0] : null);
      },
      { rootMargin: "-40% 0px -45% 0px", threshold: [0, 0.1, 0.5] },
    );
    links.forEach((link) => {
      const el = document.getElementById(link.id);
      if (el) observer.observe(el);
    });
    return () => {
      observer.disconnect();
      setActive(null);
    };
  }, [pathname]);

  useEffect(() => {
    const close = () => setMenu(false);
    window.addEventListener("resize", close);
    return () => window.removeEventListener("resize", close);
  }, []);

  return (
    <header
      className={cn(
        "sticky top-0 z-40 border-b transition-[background-color,border-color] duration-300",
        scrolled || menu ? "border-line bg-bg/90 backdrop-blur-md" : "border-transparent bg-transparent",
      )}
    >
      <div className="container-page grid h-16 grid-cols-[auto_1fr] items-center gap-4 xl:grid-cols-[1fr_auto_1fr]">
        <div className="justify-self-start">
          <Logo />
        </div>
        <nav aria-label="Main" className="hidden items-center justify-center gap-0.5 xl:flex">
          {links.map((link) => (
            <TransitionLink
              key={link.id}
              href={link.href}
              aria-current={active === link.id ? "location" : undefined}
              className="group relative whitespace-nowrap rounded-[8px] px-3 py-2 text-[14px] text-ink-2 transition-colors duration-150 hover:text-ink aria-[current=location]:text-ink"
            >
              {t(link.label)}
              <span className="absolute inset-x-3 bottom-1 h-px origin-left scale-x-0 bg-accent transition-transform duration-300 ease-soft group-hover:scale-x-100 group-aria-[current=location]:scale-x-100" />
            </TransitionLink>
          ))}
        </nav>

        <div className="flex items-center justify-self-end">
          <div className="flex items-center gap-0.5">
            <button
              type="button"
              onClick={openSearch}
              aria-label={`${t("Search")} (${mac ? "⌘K" : "Ctrl K"})`}
              title={`${t("Search")} (${mac ? "⌘K" : "Ctrl K"})`}
              className="grid size-10 place-items-center rounded-[10px] text-ink-2 transition-colors duration-150 hover:bg-hover hover:text-ink"
            >
              <Search className="size-[18px]" strokeWidth={1.5} />
            </button>
            <LanguageToggle />
            <ThemeToggle />
          </div>
          <span aria-hidden="true" className="mx-3 hidden h-5 w-px bg-line-strong md:block" />
          <div className="flex items-center gap-2">
            {session ? (
              <>
                <TransitionLink href="/workspace/account" className="hidden h-10 max-w-[160px] items-center truncate whitespace-nowrap rounded-[10px] px-3 text-[14px] text-ink-2 transition-colors hover:bg-hover hover:text-ink md:inline-flex">
                  {session.user.display_name}
                </TransitionLink>
                <TransitionLink href="/workspace" className={buttonStyles({ className: "whitespace-nowrap max-lg:hidden" })}>
                  {t("Open workspace")}
                </TransitionLink>
              </>
            ) : (
              <>
                <TransitionLink href="/login" className="hidden h-10 items-center whitespace-nowrap rounded-[10px] px-3 text-[14px] text-ink-2 transition-colors hover:bg-hover hover:text-ink md:inline-flex">
                  {t("Sign in")}
                </TransitionLink>
                <TransitionLink href="/signup" className={buttonStyles({ className: "whitespace-nowrap max-lg:hidden" })}>
                  {t("Create account")}
                </TransitionLink>
              </>
            )}
            <button
              type="button"
              aria-expanded={menu}
              aria-controls="mobile-nav"
              aria-label={menu ? "Close menu" : "Open menu"}
              onClick={() => setMenu((v) => !v)}
              className="grid size-10 place-items-center rounded-[10px] text-ink-2 transition-colors hover:bg-hover xl:hidden"
            >
              {menu ? <X className="size-[18px]" strokeWidth={1.5} /> : <Menu className="size-[18px]" strokeWidth={1.5} />}
            </button>
          </div>
        </div>
      </div>

      <div id="mobile-nav" className={cn("grid transition-[grid-template-rows] duration-300 ease-soft xl:hidden", menu ? "grid-rows-[1fr]" : "grid-rows-[0fr]")} inert={!menu}>
        <nav aria-label="Mobile" className="overflow-hidden">
          <div className="container-page grid gap-1 pb-5 pt-1">
            {links.map((link) => (
              <TransitionLink key={link.id} href={link.href} onClick={() => setMenu(false)} className="rounded-[10px] px-3 py-3 text-[16px] text-ink-2 hover:bg-hover hover:text-ink">
                {t(link.label)}
              </TransitionLink>
            ))}
            <div className="mt-3 grid grid-cols-2 gap-2">
              {session ? (
                <>
                  <TransitionLink href="/workspace/account" onClick={() => setMenu(false)} className={buttonStyles({ variant: "secondary", size: "lg" })}>
                    {session.user.display_name}
                  </TransitionLink>
                  <TransitionLink href="/workspace" onClick={() => setMenu(false)} className={buttonStyles({ size: "lg" })}>
                    {t("Open workspace")}
                  </TransitionLink>
                </>
              ) : (
                <>
                  <TransitionLink href="/login" onClick={() => setMenu(false)} className={buttonStyles({ variant: "secondary", size: "lg" })}>
                    {t("Sign in")}
                  </TransitionLink>
                  <TransitionLink href="/signup" onClick={() => setMenu(false)} className={buttonStyles({ size: "lg" })}>
                    {t("Create account")}
                  </TransitionLink>
                </>
              )}
            </div>
          </div>
        </nav>
      </div>
    </header>
  );
}
