import type { ReactNode } from "react";

import { Logo } from "@/components/site/Logo";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { Cite } from "@/components/ui/Cite";

import { RecordsRoom } from "./RecordsRoom";

/* Form on the left, the records room on the right. Below large screens the drawing sits faintly behind the form. */
export function AuthShell({ title, intro, children, footer }: { title: string; intro?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="relative grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <RecordsRoom className="pointer-events-none absolute inset-0 size-full opacity-[0.14] lg:hidden" />

      <div className="relative flex min-h-dvh flex-col px-6 py-6 sm:px-12">
        <div className="flex items-center justify-between">
          <Logo />
          <ThemeToggle className="lg:hidden" />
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

      <aside aria-hidden="true" className="relative hidden overflow-hidden border-l border-line bg-deep lg:block">
        <RecordsRoom className="absolute inset-0 size-full" />
        <div className="absolute right-6 top-6">
          <ThemeToggle />
        </div>
        <div className="absolute inset-x-8 bottom-8 rounded-[16px] border border-line-strong bg-surface p-5">
          <p className="font-serif text-[24px] leading-tight text-ink">Every answer has a source</p>
          <p className="mt-2 text-[14px] leading-[22px] text-ink-2">Answers come only from files you may open, and every action is written to a log that shows any edit.</p>
          <p className="mt-4">
            <Cite>leave-policy.pdf | 3</Cite>
          </p>
        </div>
      </aside>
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
