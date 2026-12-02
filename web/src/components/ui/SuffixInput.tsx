import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

/* A text field with fixed text after it, for names like username@company.vercel.app where only the first part is typed */
export function SuffixInput({ suffix, className, ...props }: Omit<ComponentProps<"input">, "className"> & { suffix: string; className?: string }) {
  return (
    <div
      className={cn(
        "flex h-11 w-full items-center rounded-[10px] border border-line-strong bg-transparent transition-[border-color] duration-150 focus-within:border-ink hover:border-ink-3 focus-within:hover:border-ink",
        className,
      )}
    >
      <input
        className="h-full min-w-0 flex-1 bg-transparent pl-3.5 pr-1 text-[15px] text-ink outline-none placeholder:text-ink-3 focus-visible:outline-none"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        {...props}
      />
      <span className="shrink-0 select-none pr-3.5 text-[15px] text-ink-3">{suffix}</span>
    </div>
  );
}
