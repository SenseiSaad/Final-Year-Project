"use client";

import { X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/cn";

const key = (id: string) => `docutrust.tip.${id}`;

function seen(id: string) {
  try {
    return window.localStorage.getItem(key(id)) === "done";
  } catch {
    return false;
  }
}

type Box = { top: number; left: number; arrow: number; side: "above" | "below"; width: number };
const WIDTH = 288;
const GAP = 14;

/*
  A one-time pointer: a small card with an arrow aimed at a control, shown on the first visit to a page and
  never again once dismissed. `when` lets the page hide it once the person has already done the thing.
*/
export function Coachmark({ id, target, title, text, side = "below", when = true }: { id: string; target: string; title: string; text: string; side?: "above" | "below"; when?: boolean }) {
  const [open, setOpen] = useState(false);
  const [box, setBox] = useState<Box | null>(null);

  const dismiss = useCallback(() => {
    setOpen(false);
    try {
      window.localStorage.setItem(key(id), "done");
    } catch {
      /* storage unavailable: it will show again next visit */
    }
  }, [id]);

  // Wait a moment after the page settles so the pointer does not compete with the page's own entrance
  useEffect(() => {
    if (!when || seen(id)) return;
    const timer = window.setTimeout(() => setOpen(true), 900);
    return () => window.clearTimeout(timer);
  }, [id, when]);

  const place = useCallback(() => {
    const el = document.querySelector<HTMLElement>(target);
    if (!el) return setBox(null);
    const r = el.getBoundingClientRect();
    if (r.bottom < 0 || r.top > window.innerHeight) return setBox(null);
    const width = Math.min(WIDTH, window.innerWidth - 24);
    const center = r.left + Math.min(r.width, 360) / 2;
    const left = Math.min(Math.max(center - width / 2, 12), window.innerWidth - width - 12);
    const above = side === "above";
    setBox({ top: above ? r.top - GAP : r.bottom + GAP, left, arrow: Math.min(Math.max(center - left, 20), width - 20), side, width });
  }, [target, side]);

  useEffect(() => {
    if (!open || !when) return;
    const frame = window.requestAnimationFrame(place);
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open, when, place]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && dismiss();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, dismiss]);

  if (!open || !when || !box) return null;
  const above = box.side === "above";
  return (
    <div role="status" style={{ position: "fixed", top: box.top, left: box.left, width: box.width, transform: above ? "translateY(-100%)" : undefined }} className="z-40">
      <div className="relative animate-[rise-in_320ms_var(--ease-soft)_both] rounded-[16px] border border-line-strong bg-surface p-4 shadow-window">
      <span
        aria-hidden="true"
        style={{ left: box.arrow - 6 }}
        className={cn("absolute size-3 rotate-45 border-line-strong bg-surface", above ? "-bottom-1.5 border-b border-r" : "-top-1.5 border-l border-t")}
      />
      <div className="flex items-start justify-between gap-3">
        <p className="text-[14px] font-medium leading-[22px]">{title}</p>
        <button type="button" onClick={dismiss} aria-label="Dismiss tip" className="-mr-1 -mt-1 grid size-7 shrink-0 place-items-center rounded-[8px] text-ink-3 transition-colors hover:bg-hover hover:text-ink">
          <X className="size-4" strokeWidth={1.5} />
        </button>
      </div>
      <p className="mt-1 text-[13px] leading-[20px] text-ink-2">{text}</p>
      <div className="mt-3">
        <Button size="sm" onClick={dismiss}>
          Got it
        </Button>
      </div>
      </div>
    </div>
  );
}
