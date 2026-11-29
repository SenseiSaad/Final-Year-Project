import type { ReactNode } from "react";

import { Logo } from "@/components/site/Logo";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { ThemeToggle } from "@/components/theme/ThemeToggle";

/* One plain, centred card for every sign-in page */
export function AuthShell({ title, intro, children, footer }: { title: string; intro?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col px-6 py-6 sm:px-12">
      <div className="flex items-center justify-between">
        <Logo />
        <ThemeToggle />
      </div>
      <div className="mx-auto my-auto w-full max-w-[420px] py-14">
        <h1 className="display text-[36px] sm:text-[44px]">{title}</h1>
        {intro && <p className="mt-4 text-[15px] leading-[24px] text-ink-2">{intro}</p>}
        <div className="mt-8">{children}</div>
        {footer && <p className="mt-6 text-[14px] text-ink-3">{footer}</p>}
      </div>
      <p className="flex gap-5 text-[13px] text-ink-3">
        <TransitionLink href="/privacy" className="hover:text-ink">Privacy policy</TransitionLink>
        <TransitionLink href="/terms" className="hover:text-ink">Terms of service</TransitionLink>
      </p>
    </div>
  );
}

export function AuthLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <TransitionLink href={href} className="text-ink-2 underline underline-offset-[3px] hover:text-ink">
      {children}
    </TransitionLink>
  );
}
