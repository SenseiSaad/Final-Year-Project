/* A flat architectural drawing of archive shelving: boxes on shelves, spine labels, one box singled out.
   Hairlines and tone steps only, drawn in theme tokens so it follows light and dark. Seeded, so it never changes. */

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

type Box = { x: number; y: number; w: number; h: number; lines: number; tone: boolean; picked: boolean };

function build() {
  const rand = random(20260);
  const bayW = (RIGHT - LEFT) / BAYS;
  const boxes: Box[] = [];
  for (let shelf = 0; shelf < SHELVES; shelf++) {
    const floor = TOP + (shelf + 1) * SHELF_H - 6;
    for (let bay = 0; bay < BAYS; bay++) {
      let x = LEFT + bay * bayW + POST + 6;
      const end = LEFT + (bay + 1) * bayW - POST - 6;
      // Leave one or two bays partly empty so the wall reads as in use, not tiled
      const limit = end - (rand() < 0.35 ? 40 + rand() * 90 : 0);
      while (x < limit - 28) {
        const w = Math.min(26 + Math.floor(rand() * 5) * 6, limit - x);
        const h = 104 + Math.floor(rand() * 4) * 12;
        boxes.push({ x, y: floor - h, w, h, lines: rand() < 0.5 ? 2 : 1, tone: rand() < 0.4, picked: false });
        x += w + 3;
      }
    }
  }
  // One box is picked out: the source being cited
  const pick = boxes[Math.floor(boxes.length * 0.52)];
  if (pick) pick.picked = true;
  return { boxes, bayW };
}

export function RecordsRoom({ className }: { className?: string }) {
  const { boxes, bayW } = build();
  const bottom = TOP + SHELVES * SHELF_H;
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
      {/* Boxes: each one turns solid on hover, like the picked one */}
      {boxes.map((b, i) => (
        <g key={i} className="group/book cursor-default">
          <rect
            x={b.x}
            y={b.y}
            width={b.w}
            height={b.h}
            className={`transition-[fill,stroke] duration-200 ease-soft group-hover/book:fill-ink group-hover/book:stroke-ink ${b.picked ? "fill-ink stroke-ink" : b.tone ? "fill-hover stroke-line-strong" : "fill-surface stroke-line-strong"}`}
          />
          <rect
            x={b.x + 5}
            y={b.y + 14}
            width={b.w - 10}
            height={22}
            className={`fill-bg transition-[stroke] duration-200 ease-soft group-hover/book:stroke-bg ${b.picked ? "stroke-bg" : "stroke-line"}`}
          />
          {Array.from({ length: b.lines }, (_, l) => (
            <line key={l} x1={b.x + 8} x2={b.x + b.w - 8} y1={b.y + 21 + l * 8} y2={b.y + 21 + l * 8} className="stroke-line-strong" />
          ))}
        </g>
      ))}
      {/* Base */}
      <line x1={0} x2={W} y1={bottom + 28} y2={bottom + 28} stroke="var(--line-strong)" />
      <rect x={LEFT - POST / 2} y={bottom} width={RIGHT - LEFT + POST} height={28} fill="var(--surface)" stroke="var(--line-strong)" />
    </svg>
  );
}
