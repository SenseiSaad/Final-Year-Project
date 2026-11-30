"use client";

import { ChartNoAxesColumn } from "lucide-react";
import { useCallback } from "react";

import { useResource } from "@/hooks/useResource";
import { cn } from "@/lib/cn";
import { formatBytes } from "@/lib/workspace-api";

import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

export type Usage = {
  limits: {
    documents: { used: number; limit: number };
    storage_bytes: { used: number; limit: number };
    questions_today: { used: number; limit: number };
  };
  totals: {
    members: number;
    documents: number;
    passages: number;
    questions_30d: number;
    answered_30d: number;
    refused_30d: number;
    refusal_rate: number | null;
    active_askers_30d: number;
    response_ms: { samples: number; average: number | null; median: number | null; p95: number | null };
    first_token_ms: { samples: number; median: number | null };
    ratings: { helpful: number; not_helpful: number; unrated: number };
  };
  daily: { date: string; questions: number; refused: number }[];
  top_askers: { id: number; name: string; questions: number }[];
};

const description = "How much of the workspace's allowance is used, and how people are asking questions.";

export function UsageView() {
  const { boot } = useWorkspace();
  if (!boot) {
    return (
      <Page>
        <PageHeader title="Usage" description={description} />
        <Card className="mt-8 p-2" aria-busy="true">
          <Skeleton className="h-20" />
        </Card>
      </Page>
    );
  }
  if (!boot.capabilities.view_usage) {
    return (
      <Page>
        <PageHeader title="Usage" />
        <Card className="mt-8">
          <EmptyState icon={ChartNoAxesColumn} title="Usage is restricted" text="Your role does not hold the usage permission." />
        </Card>
      </Page>
    );
  }
  return <Loaded />;
}

function Loaded() {
  const { request } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<Usage>("/usage/", { signal }), [request]);
  const { data, error, reload } = useResource(load);

  return (
    <Page>
      <PageHeader title="Usage" description={description} />
      {error && !data && <div className="mt-8"><ErrorNote message={error} onRetry={reload} /></div>}
      {!data && !error && (
        <div className="mt-8 grid gap-4 sm:grid-cols-3" aria-busy="true">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-28 rounded-[16px]" />)}
        </div>
      )}
      {data && <Body usage={data} />}
    </Page>
  );
}

function Meter({ label, used, limit, text }: { label: string; used: number; limit: number; text: string }) {
  const ratio = limit ? Math.min(1, used / limit) : 0;
  const near = ratio >= 0.9;
  return (
    <Card className="p-5">
      <p className="text-[14px] text-ink-2">{label}</p>
      <p className="mt-2 text-[20px] font-medium tabular-nums">{text}</p>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={limit}
        aria-valuenow={used}
        className="mt-4 h-1.5 overflow-hidden rounded-[6px] bg-raised"
      >
        <div className={cn("h-full rounded-[6px] transition-[width] duration-500", near ? "bg-danger" : "bg-ink")} style={{ width: `${ratio * 100}%` }} />
      </div>
      {near && <p className="mt-2 text-[13px] text-danger">Almost at the limit</p>}
    </Card>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-[12px] border border-line px-4 py-3">
      <p className="text-[13px] text-ink-3">{label}</p>
      <p className="mt-1 text-[20px] font-medium tabular-nums">{value}</p>
      {hint && <p className="mt-0.5 text-[13px] text-ink-3">{hint}</p>}
    </div>
  );
}

const seconds = (ms: number | null) => (ms === null ? "None yet" : `${(ms / 1000).toFixed(1)} s`);
const helpfulText = (r: { helpful: number; not_helpful: number }) => (r.helpful + r.not_helpful ? `${Math.round((r.helpful / (r.helpful + r.not_helpful)) * 100)}%` : "No ratings yet");

const day = new Intl.DateTimeFormat("en", { month: "short", day: "numeric" });

function Body({ usage }: { usage: Usage }) {
  const { limits, totals, daily, top_askers } = usage;
  const peak = Math.max(1, ...daily.map((d) => d.questions));
  const rate = totals.refusal_rate === null ? "No answers yet" : `${Math.round(totals.refusal_rate * 100)}%`;
  return (
    <div className="mt-8 grid gap-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Meter label="Documents" used={limits.documents.used} limit={limits.documents.limit} text={`${limits.documents.used} of ${limits.documents.limit}`} />
        <Meter
          label="Storage"
          used={limits.storage_bytes.used}
          limit={limits.storage_bytes.limit}
          text={`${formatBytes(limits.storage_bytes.used)} of ${formatBytes(limits.storage_bytes.limit)}`}
        />
        <Meter label="Questions today" used={limits.questions_today.used} limit={limits.questions_today.limit} text={`${limits.questions_today.used} of ${limits.questions_today.limit}`} />
      </div>

      <Card className="p-5">
        <h2 className="text-[16px] font-medium">Questions per day</h2>
        <p className="mt-1 text-[14px] text-ink-2">The last 14 days. The darker part of each bar is questions that found no permitted source.</p>
        <div className="mt-6 flex h-40 items-end gap-1.5" role="img" aria-label={`Questions per day, peak ${peak}`}>
          {daily.map((d) => {
            const height = (d.questions / peak) * 100;
            const refused = d.questions ? (d.refused / d.questions) * 100 : 0;
            return (
              <div key={d.date} className="group relative flex h-full flex-1 flex-col justify-end" title={`${day.format(new Date(d.date))}: ${d.questions} questions, ${d.refused} refused`}>
                <div className="relative w-full overflow-hidden rounded-t-[4px] bg-ink-3/40" style={{ height: `${Math.max(d.questions ? 3 : 0, height)}%` }}>
                  <div className="absolute inset-x-0 bottom-0 bg-ink" style={{ height: `${refused}%` }} />
                </div>
              </div>
            );
          })}
        </div>
        <div className="mt-2 flex justify-between text-[12px] text-ink-3 tabular-nums">
          <span>{day.format(new Date(daily[0].date))}</span>
          <span>{day.format(new Date(daily[daily.length - 1].date))}</span>
        </div>
      </Card>

      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card className="p-5">
          <h2 className="text-[16px] font-medium">Last 30 days</h2>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <Stat label="Questions" value={String(totals.questions_30d)} />
            <Stat label="People asking" value={`${totals.active_askers_30d} of ${totals.members}`} />
            <Stat label="Answered with a source" value={String(totals.answered_30d)} />
            <Stat label="No permitted source" value={String(totals.refused_30d)} hint={`Refusal rate ${rate}`} />
            <Stat label="Median answer time" value={seconds(totals.response_ms.median)} hint={totals.response_ms.samples ? `Average ${seconds(totals.response_ms.average)}, slowest 5% over ${seconds(totals.response_ms.p95)}` : "No answers timed yet"} />
            <Stat label="Time to first word" value={seconds(totals.first_token_ms.median)} hint={totals.first_token_ms.samples ? "Median, streamed answers" : "Appears once answers stream"} />
            <Stat label="Marked helpful" value={helpfulText(totals.ratings)} hint={`${totals.ratings.helpful} helpful, ${totals.ratings.not_helpful} not helpful`} />
            <Stat label="Documents" value={String(totals.documents)} />
            <Stat label="Indexed passages" value={String(totals.passages)} />
          </div>
        </Card>
        <Card className="p-5">
          <h2 className="text-[16px] font-medium">Who asks the most</h2>
          {top_askers.length === 0 ? (
            <p className="mt-4 text-[14px] text-ink-2">No questions in the last 30 days.</p>
          ) : (
            <ol className="mt-4 divide-y divide-line">
              {top_askers.map((a) => (
                <li key={a.id} className="flex h-10 items-center justify-between gap-3 text-[14px]">
                  <span className="min-w-0 truncate">{a.name}</span>
                  <span className="tabular-nums text-ink-2">{a.questions}</span>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </div>
  );
}
