"use client";

import { useId, useRef } from "react";

import { cn } from "@/lib/cn";

import { useLiquidTheme } from "./useLiquidTheme";

const RAYS = Array.from({ length: 8 }, (_, i) => i * 45);

/*
  One click flips between the dark and light theme; the change opens out from this button.
  The icon shows the theme you will switch to: a sun in dark mode, a moon in light mode. The sun's rays fold in and a
  shadow slides across the disc to make the crescent.
*/
export function ThemeToggle({ className }: { className?: string }) {
  const { dark, next, toggle } = useLiquidTheme();
  const button = useRef<HTMLButtonElement>(null);
  const mask = `theme-mask-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const sun = dark;

  function onClick() {
    const rect = button.current?.getBoundingClientRect();
    toggle(rect ? { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 } : undefined);
  }

  return (
    <button
      ref={button}
      type="button"
      onClick={onClick}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
      className={cn(
        "group relative grid size-10 place-items-center rounded-[10px] text-ink-2 transition-[background-color,color,transform] duration-150 hover:bg-hover hover:text-ink active:scale-90",
        className,
      )}
    >
      <svg
        viewBox="0 0 24 24"
        aria-hidden="true"
        className={cn(
          "size-[20px] transition-transform duration-700 ease-soft group-hover:rotate-[22deg]",
          sun ? "rotate-0" : "-rotate-[30deg]",
        )}
      >
        <defs>
          <mask id={mask}>
            <rect width="24" height="24" fill="#fff" />
            <circle
              cx="12"
              cy="12"
              r="8"
              fill="#000"
              className="transition-transform duration-700 ease-soft"
              style={{ transform: sun ? "translate(14px, -14px)" : "translate(5px, -4px)" }}
            />
          </mask>
        </defs>
        <circle
          cx="12"
          cy="12"
          fill="currentColor"
          mask={`url(#${mask})`}
          className="transition-[r] duration-700 ease-soft"
          r={sun ? 4.5 : 8.5}
          style={{ r: sun ? "4.5px" : "8.5px" }}
        />
        <g
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          className="origin-center transition-[transform,opacity] duration-700 ease-soft [transform-box:view-box]"
          style={{ transform: sun ? "rotate(0deg) scale(1)" : "rotate(-90deg) scale(0.4)", opacity: sun ? 1 : 0 }}
        >
          {RAYS.map((angle) => (
            <line key={angle} x1="12" y1="2.2" x2="12" y2="4.6" transform={`rotate(${angle} 12 12)`} />
          ))}
        </g>
      </svg>
    </button>
  );
}
