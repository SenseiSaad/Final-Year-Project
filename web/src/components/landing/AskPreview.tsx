"use client";

import { ArrowUp, ChevronDown, FileText } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { useReducedMotion } from "@/components/motion/useReducedMotion";
import { cn } from "@/lib/cn";
import { useLanguage } from "@/lib/i18n";
import { askSamples } from "@/lib/samples";

/*
  The sample chat on the home page. The question and answer come first, the sources sit under the answer as one
  row per file (collapsed; press a row to read the passage), and the input stays at the bottom. The whole card fits
  the first screen: only the conversation scrolls, never the page.
  At rest the finished conversation is shown. Choosing a language plays it: the question types, the answer streams
  in, and the source rows appear.
*/

type Phase = "typing" | "searching" | "streaming" | "done";

/* The plain answer, split into words so it can stream in. Sources are shown after it, never inside it. */
function tokenize(answer: (string | { cite: string })[]) {
  const text = answer.filter((piece): piece is string => typeof piece === "string").join("").replace(/\s+([.,])/g, "$1");
  return text.match(/\S+\s*|\s+/g) ?? [];
}

const fileOf = (ref: string) => ref.split(" | ")[0];
const pageOf = (ref: string) => ref.split(" | ")[1];

export function AskPreview() {
  const { t } = useLanguage();
  const reduce = useReducedMotion();
  const [index, setIndex] = useState(0);
  const [played, setPlayed] = useState(false);
  const [run, setRun] = useState(0);
  const [typed, setTyped] = useState(0);
  const [shown, setShown] = useState(0);
  const [phase, setPhase] = useState<Phase>("typing");
  const [open, setOpen] = useState<string | null>(null);

  const sample = askSamples[index];
  const tokens = useMemo(() => tokenize(sample.answer), [sample]);
  const passages = useMemo(() => Object.values(sample.sources), [sample]);
  const files = useMemo(() => [...new Set(passages.map((p) => fileOf(p.ref)))], [passages]);

  // Until a language is chosen (or for reduced motion) the finished conversation is shown
  const settled = !played || reduce;
  const question = settled ? sample.question : sample.question.slice(0, typed);
  const answer = settled ? tokens.join("") : tokens.slice(0, shown).join("");
  const state: Phase = settled ? "done" : phase;

  useEffect(() => {
    if (settled) return;
    const timers: number[] = [];
    const later = (fn: () => void, ms: number) => timers.push(window.setTimeout(fn, ms));
    let at = 120;
    for (let i = 1; i <= sample.question.length; i++) {
      at += 16;
      later(() => setTyped(i), at);
    }
    later(() => setPhase("searching"), (at += 120));
    at += 420;
    later(() => setPhase("streaming"), at);
    tokens.forEach((_, i) => {
      at += 24;
      later(() => setShown(i + 1), at);
    });
    later(() => setPhase("done"), (at += 80));
    return () => timers.forEach(clearTimeout);
  }, [settled, sample, tokens, run]);

  /* Choosing a language plays that conversation from the start. Choosing the one already showing replays it. */
  function pick(next: number) {
    setTyped(0);
    setShown(0);
    setPhase("typing");
    setOpen(null);
    setPlayed(true);
    setRun((n) => n + 1);
    setIndex(next);
  }

  return (
    <div className="flex h-[min(560px,calc(100dvh-9rem))] min-h-[440px] flex-col overflow-hidden rounded-[20px] bg-surface shadow-window">
      <div className="flex shrink-0 items-center justify-between px-6 pt-5">
        <span className="text-[13px] text-ink-3">{t("Sample workspace")}</span>
        <div className="flex gap-1" role="group" aria-label="Sample question">
          {askSamples.map((s, i) => (
            <button
              key={s.label}
              type="button"
              onClick={() => pick(i)}
              aria-pressed={i === index}
              className={cn("h-8 rounded-[8px] px-3 text-[13px] transition-colors duration-150", i === index ? "bg-raised text-ink" : "text-ink-3 hover:text-ink")}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto overscroll-contain px-6 pb-6 pt-6" aria-live="polite">
        <div className="flex justify-end">
          <p className="max-w-[88%] rounded-[16px] rounded-br-[6px] bg-ink px-4 py-2.5 text-[15px] leading-[24px] text-on-ink">
            {question}
            {state === "typing" && <span className="ml-px inline-block h-4 w-px translate-y-[3px] bg-on-ink/70" aria-hidden="true" />}
            &#8203;
          </p>
        </div>

        <div>
          {state === "searching" && <p className="text-[14px] leading-[26px] text-ink-3">{t("Searching your documents")}</p>}
          {(state === "streaming" || state === "done") && <p className="text-[16px] leading-[27px] text-ink">{answer}</p>}

          {state === "done" && (
            <div className={cn("mt-5", !settled && "animate-[rise-in_340ms_var(--ease-soft)_both]")}>
              <div className="flex items-baseline justify-between gap-4">
                <p className="text-[13px] font-medium text-ink">{t("Sources")}</p>
                <p className="font-mono text-[12px] text-ink-3">{sample.meta}</p>
              </div>
              <ul className="mt-3 grid gap-2">
                {files.map((name) => {
                  const mine = passages.filter((p) => fileOf(p.ref) === name);
                  const isOpen = open === name;
                  const panel = `source-${index}-${name.replace(/[^a-z0-9]/gi, "")}`;
                  return (
                    <li key={name} className="overflow-hidden rounded-[12px] bg-raised">
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-controls={panel}
                        onClick={() => setOpen(isOpen ? null : name)}
                        className="flex w-full items-center gap-3 px-4 py-2.5 text-left transition-colors duration-150 hover:bg-hover"
                      >
                        <FileText className="size-4 shrink-0 text-accent" strokeWidth={1.5} />
                        <span className="min-w-0 flex-1 truncate text-[13px] font-medium text-ink">{name}</span>
                        <span className="shrink-0 font-mono text-[12px] text-ink-3">p. {mine.map((p) => pageOf(p.ref)).join(", ")}</span>
                        <ChevronDown className={cn("size-4 shrink-0 text-ink-3 transition-transform duration-300 ease-soft", isOpen && "rotate-180")} strokeWidth={1.5} />
                      </button>
                      <div
                        className="grid transition-[grid-template-rows] duration-300 ease-soft"
                        style={{ gridTemplateRows: isOpen ? "1fr" : "0fr" }}
                      >
                        <div className="min-h-0 overflow-hidden" id={panel} inert={!isOpen}>
                          <div className="space-y-3 px-4 pb-3.5">
                            <p className="text-[13px] leading-[20px] text-ink-3">{sample.files[name]}</p>
                            {mine.map((p) => (
                              <p key={p.ref} className="border-l-2 border-accent/40 pl-3 text-[13px] leading-[21px] text-ink-2">
                                <span className="font-mono text-[11px] text-ink-3">p. {pageOf(p.ref)} </span>
                                {p.text.split(p.highlight)[0]}
                                <mark className="rounded-[3px] bg-mark px-0.5 text-ink">{p.highlight}</mark>
                                {p.text.split(p.highlight)[1]}
                              </p>
                            ))}
                          </div>
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>
      </div>

      <div aria-hidden="true" className="mx-4 mb-4 flex h-12 shrink-0 items-center justify-between rounded-[12px] bg-raised pl-4 pr-1.5">
        <span className="text-[15px] text-ink-3">{t("Ask in English or Roman Urdu")}</span>
        <span className="grid size-9 place-items-center rounded-[10px] bg-ink text-on-ink">
          <ArrowUp className="size-4" strokeWidth={1.75} />
        </span>
      </div>
    </div>
  );
}
