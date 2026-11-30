"use client";

import { useState } from "react";

/* A flat architectural drawing of archive shelving. Nothing is lit at rest; the book under the cursor turns solid
   and a small label names the file. Hairlines and tone steps only, drawn in theme tokens so it follows light and dark.
   Seeded, so it never changes between renders. */

function random(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
}

const W = 720;
const H = 960;
const LEFT = 48;
const RIGHT = 672;
const BAYS = 3;
const SHELVES = 5;
const TOP = 72;
const SHELF_H = 172;
const POST = 6;

const KINDS = [
  { ext: "pdf", label: "PDF document" },
  { ext: "docx", label: "Word document" },
  { ext: "pptx", label: "PowerPoint presentation" },
  { ext: "pdf", label: "PDF document" },
  { ext: "docx", label: "Word document" },
  { ext: "txt", label: "Text file" },
  { ext: "md", label: "Markdown note" },
];
const NAMES = [
  "Leave policy", "Q3 roadmap", "Vendor contract", "Onboarding guide", "Expense rules", "Security handbook",
  "Board minutes", "Safety checklist", "Remote work policy", "Pricing sheet", "Hiring plan", "Travel policy",
  "Brand guidelines", "Incident report", "Sales playbook", "Data retention", "Quarterly review", "Procurement steps",
  "Customer survey", "Office handbook", "Training schedule", "Audit findings", "Product brief", "Meeting notes",
];

type Box = { x: number; y: number; w: number; h: number; lines: number; tone: boolean; file: string; kind: string };

function build() {
  const rand = random(20260);
  const bayW = (RIGHT - LEFT) / BAYS;
  const boxes: Box[] = [];
  let n = 0;
  for (let shelf = 0; shelf < SHELVES; shelf++) {
    const floor = TOP + (shelf + 1) * SHELF_H - 6;
    for (let bay = 0; bay < BAYS; bay++) {
      let x = LEFT + bay * bayW + POST + 6;
      const end = LEFT + (bay + 1) * bayW - POST - 6;
      // Leave some bays partly empty so the wall reads as in use, not tiled
      const limit = end - (rand() < 0.35 ? 40 + rand() * 90 : 0);
      while (x < limit - 28) {
        const w = Math.min(26 + Math.floor(rand() * 5) * 6, limit - x);
        const h = 104 + Math.floor(rand() * 4) * 12;
        const kind = KINDS[Math.floor(rand() * KINDS.length)];
        const name = NAMES[(n * 7 + Math.floor(rand() * NAMES.length)) % NAMES.length];
        boxes.push({ x, y: floor - h, w, h, lines: rand() < 0.5 ? 2 : 1, tone: rand() < 0.4, file: `${name}.${kind.ext}`, kind: kind.label });
        x += w + 3;
        n++;
      }
    }
  }
  return { boxes, bayW };
}

const { boxes, bayW } = build();

export function RecordsRoom({ className }: { className?: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const bottom = TOP + SHELVES * SHELF_H;
  const tip = hover === null ? null : boxes[hover];
  const tipW = tip ? Math.max(tip.file.length * 7.2, tip.kind.length * 6.4) + 24 : 0;
  const tipX = tip ? Math.min(Math.max(tip.x + tip.w / 2 - tipW / 2, 8), W - tipW - 8) : 0;
  const tipY = tip ? Math.max(tip.y - 52, 6) : 0;

  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid slice" aria-hidden="true" className={className}>
      {/* Uprights */}
      {Array.from({ length: BAYS + 1 }, (_, i) => (
        <rect key={i} x={LEFT + i * bayW - POST / 2} y={TOP - 12} width={POST} height={bottom - TOP + 12} fill="var(--surface)" stroke="var(--line-strong)" />
      ))}
      {/* Shelves */}
      {Array.from({ length: SHELVES + 1 }, (_, i) => (
        <rect key={i} x={LEFT - POST / 2} y={TOP + i * SHELF_H - 6} width={RIGHT - LEFT + POST} height={6} fill="var(--surface)" stroke="var(--line-strong)" />
      ))}
      {/* Books */}
      {boxes.map((b, i) => {
        const on = hover === i;
        return (
          <g key={i} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover((h) => (h === i ? null : h))} className="cursor-default">
            <rect
              x={b.x}
              y={b.y}
              width={b.w}
              height={b.h}
              fill={on ? "var(--ink)" : b.tone ? "var(--hover)" : "var(--surface)"}
              stroke={on ? "var(--ink)" : "var(--line-strong)"}
              className="transition-[fill,stroke] duration-200"
            />
            <rect x={b.x + 5} y={b.y + 14} width={b.w - 10} height={22} fill="var(--bg)" stroke={on ? "var(--bg)" : "var(--line)"} className="transition-[stroke] duration-200" />
            {Array.from({ length: b.lines }, (_, l) => (
              <line key={l} x1={b.x + 8} x2={b.x + b.w - 8} y1={b.y + 21 + l * 8} y2={b.y + 21 + l * 8} stroke="var(--line-strong)" />
            ))}
          </g>
        );
      })}
      {/* Base */}
      <line x1={0} x2={W} y1={bottom + 28} y2={bottom + 28} stroke="var(--line-strong)" />
      <rect x={LEFT - POST / 2} y={bottom} width={RIGHT - LEFT + POST} height={28} fill="var(--surface)" stroke="var(--line-strong)" />
      {/* The label sits on top of every book */}
      {tip && (
        <g pointerEvents="none">
          <rect x={tipX} y={tipY} width={tipW} height={42} rx={8} fill="var(--surface)" stroke="var(--line-strong)" />
          <text x={tipX + 12} y={tipY + 18} fontSize={12} fontFamily="var(--font-mono, monospace)" fill="var(--ink)">
            {tip.file}
          </text>
          <text x={tipX + 12} y={tipY + 34} fontSize={11} fontFamily="var(--font-sans, sans-serif)" fill="var(--ink-2)">
            {tip.kind}
          </text>
        </g>
      )}
    </svg>
  );
}
