"use client";

import { useInView } from "@/components/motion/useInView";
import { useLanguage } from "@/lib/i18n";
import { cn } from "@/lib/cn";

import { SectionHead } from "./SectionHead";

/*
  Results of the project's evaluation suite (backend: manage.py eval_run, eval/results/summary.json) next to the
  targets set in the proposal. Values are copied from that file; update them here when the evaluation is re-run.
*/

type Bar = { label: string; value: number; display: string; target?: number; targetLabel?: string; muted?: boolean };
type Question = { id: string; title: string; measure: string; bars: Bar[]; note: string };

const QUESTIONS: Question[] = [
  {
    id: "RQ1",
    title: "Roman Urdu questions against English documents",
    measure: "Top-3 retrieval precision, 108 questions over 36 documents",
    bars: [
      { label: "Hybrid, 70% vector and 30% BM25", value: 100, display: "100%", target: 85, targetLabel: "Target 85%" },
      { label: "BM25 keyword only, Roman Urdu", value: 85.2, display: "85.2%", target: 85, muted: true },
    ],
    note: "Embeddings close the gap keyword search leaves on Roman Urdu wording.",
  },
  {
    id: "RQ2",
    title: "Detecting leave and meeting requests",
    measure: "180 labelled chat messages in English and Roman Urdu",
    bars: [
      { label: "Intent accuracy", value: 100, display: "100%", target: 88, targetLabel: "Target 88%" },
      { label: "Normal questions with no false action", value: 100, display: "100%", target: 95, targetLabel: "Target 95%" },
    ],
    note: "Detection uses fixed rules on template-written messages, so the score is optimistic.",
  },
  {
    id: "RQ3",
    title: "QR attendance and the strike rule",
    measure: "12 simulated months for 6 people",
    bars: [{ label: "Person-months with correct absences and strikes", value: 100, display: "72 of 72" }],
    note: "Absences count business days without a check-in; accounts froze at the third strike.",
  },
  {
    id: "RQ4",
    title: "Company separation and document permissions",
    measure: "45 attempts to read, edit, share or cite another workspace's or a restricted file",
    bars: [{ label: "Attempts blocked", value: 100, display: "45 of 45", targetLabel: "Target 0% breach" }],
    note: "Covers search, open, download, versions, sharing, chat retrieval and deletion.",
  },
  {
    id: "RQ5",
    title: "Local model against hosted model",
    measure: "Median time to first token and answers containing the expected value",
    bars: [
      { label: "Gemini, first token 1.82 s", value: 100, display: "100% correct", targetLabel: "Target under 2.5 s" },
      { label: "Local smollm2 135M, first token 0.37 s", value: 77.8, display: "77.8% correct", muted: true },
    ],
    note: "The small local model answers faster; the hosted model answers more accurately.",
  },
];

export function Research() {
  const { t } = useLanguage();
  return (
    <section id="research" aria-labelledby="research-title" className="relative isolate overflow-hidden py-28 md:py-36">
      <div className="container-page">
        <SectionHead
          id="research-title"
          title="Measured against the proposal"
          lead="Five research questions, each with a reproducible evaluation. Results come from the project's own test suite on synthetic data, next to the targets set before the work began."
        />
        <ol className="mt-16 grid gap-4 lg:grid-cols-2">
          {QUESTIONS.map((q, i) => (
            <ResearchCard key={q.id} question={q} wide={i === QUESTIONS.length - 1} />
          ))}
        </ol>
        <p className="mt-8 max-w-[48rem] text-[13px] leading-[21px] text-ink-3">
          {t("The evaluation data was written by the project team from templates, so these numbers are an upper bound. A held-out set written by others is part of the remaining work.")}
        </p>
      </div>
    </section>
  );
}

function ResearchCard({ question, wide }: { question: Question; wide: boolean }) {
  const { t } = useLanguage();
  const [ref, seen] = useInView<HTMLLIElement>();
  return (
    <li ref={ref} data-reveal className={cn("edge-card p-6 sm:p-7", wide && "lg:col-span-2")}>
      <div className="flex items-start gap-4">
        <span className="rounded-[6px] border border-line-strong px-2 py-1 font-mono text-[12px] text-ink">{question.id}</span>
        <div className="min-w-0">
          <h3 className="text-[17px] font-medium tracking-[-0.005em]">{t(question.title)}</h3>
          <p className="mt-1 text-[13px] text-ink-3">{t(question.measure)}</p>
        </div>
      </div>
      <div className={cn("mt-6 grid gap-5", wide && "lg:grid-cols-2 lg:gap-8")}>
        {question.bars.map((bar, i) => (
          <div key={bar.label}>
            <div className="flex items-baseline justify-between gap-4 text-[13px]">
              <span className="text-ink-2">{t(bar.label)}</span>
              <span className={cn("font-mono tabular-nums", bar.muted ? "text-ink-2" : "text-ink")}>{bar.display}</span>
            </div>
            <div className="relative mt-2 h-2 rounded-full bg-line">
              <span
                className={cn(
                  "absolute inset-y-0 left-0 origin-left rounded-full transition-transform duration-[1400ms] ease-soft",
                  bar.muted ? "bg-silver/60" : "bg-accent",
                )}
                style={{ width: `${bar.value}%`, transform: seen ? "scaleX(1)" : "scaleX(0)", transitionDelay: `${i * 200}ms` }}
              />
              {bar.target !== undefined && (
                <span className="absolute -inset-y-1 w-px bg-oxblood" style={{ left: `${bar.target}%` }} title={bar.targetLabel} />
              )}
            </div>
            {bar.targetLabel && <p className="mt-1.5 text-[11px] text-ink-3">{t(bar.targetLabel)}</p>}
          </div>
        ))}
      </div>
      <p className="mt-5 border-t border-line pt-4 text-[13px] leading-[21px] text-ink-2">{t(question.note)}</p>
    </li>
  );
}
