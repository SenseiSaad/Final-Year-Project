"use client";

import gsap from "gsap";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Field";
import { Spinner } from "@/components/ui/Spinner";
import { useResource } from "@/hooks/useResource";
import { downloadAuditCsv, errorMessage, type AuditPerson } from "@/lib/workspace-api";

import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";
import { CopyButton } from "./CopyButton";
import { EventFeed } from "./EventFeed";
import { PeopleList } from "./PeopleList";

type Verify = { valid: boolean; events_checked: number; first_invalid_sequence: number | null; head_hash: string };
type Summary = { people: AuditPerson[]; total_events: number; head_hash: string | null };
type Outcome = Verify & { visible: boolean };

const filters = [
  { value: "", label: "All activity" },
  { value: "chat.", label: "Questions and chats" },
  { value: "document.", label: "Documents" },
  { value: "team.", label: "Team chat" },
  { value: "department.", label: "Departments" },
  { value: "auth.", label: "Sign-ins and passwords" },
  { value: "member.", label: "People and access" },
  { value: "invite.", label: "Invitations" },
  { value: "moderation.", label: "Moderation" },
  { value: "attendance.", label: "Attendance" },
  { value: "meeting.", label: "Meetings" },
  { value: "role.", label: "Roles" },
  { value: "audit.", label: "Audit access" },
];

const description = "Who did what, when and from where. Every action is written to a tamper-evident chain you can verify.";

export function AuditView() {
  const { boot } = useWorkspace();
  if (!boot) {
    return (
      <Page>
        <PageHeader title="Activity" description={description} />
        <Card className="mt-8 p-2" aria-busy="true">
          <Skeleton className="h-20" />
        </Card>
      </Page>
    );
  }
  if (!boot.capabilities.view_audit) {
    return (
      <Page>
        <PageHeader title="Activity" />
        <Card className="mt-8">
          <EmptyState icon={ShieldAlert} title="The audit log is restricted" text="Your role does not hold the audit permission." />
        </Card>
      </Page>
    );
  }
  return <Ledger />;
}

function Ledger() {
  const { request } = useWorkspace();
  const [version, setVersion] = useState(0);
  const [person, setPerson] = useState<AuditPerson | null>(null);
  const [type, setType] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [search, setSearch] = useState("");
  const [needle, setNeedle] = useState("");
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [phase, setPhase] = useState<"idle" | "running">("idle");
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const ledgerRef = useRef<HTMLElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const mmRef = useRef<gsap.MatchMedia | null>(null);

  const loadSummary = useCallback((signal: AbortSignal) => request<Summary>(`/audit/summary/?v=${version}`, { signal }), [request, version]);
  const summary = useResource(loadSummary);

  useEffect(() => () => mmRef.current?.revert(), []);

  const query = new URLSearchParams(
    Object.entries({ type, from, to, q: needle }).filter(([, value]) => value),
  ).toString();

  async function exportCsv() {
    setExporting(true);
    setExportError(null);
    try {
      await downloadAuditCsv(query);
      setVersion((value) => value + 1);
    } catch (error) {
      setExportError(errorMessage(error));
    } finally {
      setExporting(false);
    }
  }

  /* A quick check-down over the rows on screen, 20ms apart, then the verdict */
  function playChecks(result: Verify) {
    const bad = result.first_invalid_sequence;
    const rows = Array.from(ledgerRef.current?.querySelectorAll<HTMLElement>("[data-row][data-seq]") ?? []);
    const ticks = rows
      .filter((row) => bad === null || Number(row.dataset.seq) < bad)
      .map((row) => row.querySelector<SVGElement>("[data-tick]"))
      .filter((tick): tick is SVGElement => tick !== null);
    const visible = bad !== null && rows.some((row) => Number(row.dataset.seq) === bad);

    const finish = () => {
      setOutcome({ ...result, visible });
      setPhase("idle");
      setVersion((value) => value + 1);
    };

    mmRef.current?.revert();
    const mm = gsap.matchMedia();
    mmRef.current = mm;
    mm.add({ motion: "(prefers-reduced-motion: no-preference)" }, (context) => {
      if (!context.conditions?.motion || ticks.length === 0) {
        gsap.set(ticks, { opacity: 1 });
        finish();
        return;
      }
      gsap.fromTo(
        ticks,
        { opacity: 0, scale: 0.5, transformOrigin: "50% 50%" },
        { opacity: 1, scale: 1, duration: 0.2, ease: "power2.out", stagger: 0.02, onComplete: finish },
      );
    });
  }

  async function verify() {
    mmRef.current?.revert();
    setPhase("running");
    setOutcome(null);
    setVerifyError(null);
    try {
      playChecks(await request<Verify>("/audit/verify/"));
    } catch (failure) {
      setVerifyError(errorMessage(failure));
      setPhase("idle");
    }
  }

  function openPerson(next: AuditPerson | null) {
    setPerson(next);
    setOutcome(null);
    requestAnimationFrame(() => {
      headingRef.current?.focus({ preventScroll: true });
    });
  }

  const head = summary.data?.head_hash ?? null;
  const total = summary.data?.total_events;
  const broken = outcome && !outcome.valid ? outcome.first_invalid_sequence : null;

  return (
    <Page>
      <PageHeader title="Activity" description={description} />

      <Card className="mt-8 p-5">
        <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
          <dl className="flex flex-wrap gap-x-10 gap-y-3">
            <div>
              <dt className="text-[13px] text-ink-3">Entries</dt>
              <dd className="mt-1 text-[18px] font-medium tabular-nums">{total ?? <span className="text-ink-3">…</span>}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-[13px] text-ink-3">Head hash</dt>
              <dd className="mt-1 flex h-7 items-center gap-1">
                {head ? (
                  <>
                    <code className="font-mono text-[13px]" title={head}>
                      {head.slice(0, 10)}…{head.slice(-8)}
                    </code>
                    <CopyButton value={head} label="Copy head hash" />
                  </>
                ) : (
                  <span className="text-[14px] text-ink-3">{summary.data ? "None yet" : "…"}</span>
                )}
              </dd>
            </div>
          </dl>
          <Button onClick={verify} loading={phase === "running"}>
            <ShieldCheck className="size-[18px]" strokeWidth={1.5} />
            Verify chain
          </Button>
        </div>

        <div role="status" aria-live="polite">
          {phase === "running" && (
            <p className="mt-4 flex items-center gap-2 border-t border-line pt-4 text-[14px] text-ink-2">
              <Spinner className="size-4" />
              Recomputing every hash
            </p>
          )}
          {outcome && (
            <div className="mt-4 border-t border-line pt-4 text-[14px]">
              {outcome.valid ? (
                <p className="flex items-center gap-2 font-medium text-ok">
                  <ShieldCheck className="size-[18px] shrink-0" strokeWidth={1.5} />
                  Chain intact: {outcome.events_checked} entries verified
                </p>
              ) : (
                <>
                  <p className="flex items-center gap-2 font-medium text-danger">
                    <ShieldAlert className="size-[18px] shrink-0" strokeWidth={1.5} />
                    Chain broken at entry {outcome.first_invalid_sequence}
                  </p>
                  <p className="mt-1 text-ink-2">
                    {outcome.events_checked} earlier entries verified. Entry {outcome.first_invalid_sequence} no longer matches its hash or its link to the entry before it.
                    {!outcome.visible && " It is not in the entries loaded below."}
                  </p>
                </>
              )}
            </div>
          )}
        </div>
        {verifyError && (
          <div className="mt-4">
            <ErrorNote message={verifyError} />
          </div>
        )}
      </Card>

      <div className="mt-8 grid items-start gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
        <div className="lg:sticky lg:top-6">
          {summary.error && <ErrorNote message={summary.error} onRetry={summary.reload} />}
          {summary.loading && !summary.data && (
            <Card className="grid gap-1 p-2" aria-busy="true" aria-label="Loading people">
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} className="h-14" />
              ))}
            </Card>
          )}
          {summary.data && <PeopleList people={summary.data.people} total={total} selectedId={person?.id ?? null} onSelect={openPerson} />}
        </div>

        <section ref={ledgerRef} aria-labelledby="audit-events" className="min-w-0">
          <div className="mb-4">
            <h2 id="audit-events" ref={headingRef} tabIndex={-1} className="rounded-[6px] text-[18px] font-medium">
              {person ? person.display_name : "Everyone"}
            </h2>
            <p className="mt-1 text-[14px] text-ink-2">
              {person ? (
                <>
                  {person.role.name} · {person.department?.name ?? "No department"}
                  {person.status !== "active" && ` · ${person.status === "frozen" ? "Frozen" : "Access paused"}`} · {person.searches} searches, {person.uploads} uploads, {person.shares} shares
                </>
              ) : (
                "Select a person on the left to see only what they did. Select an entry to see when, where and the full details."
              )}
            </p>
            {person && (
              <p className="mt-1 text-[13px] text-ink-3">
                Pause or restore access from <Link href="/workspace/members" className="underline underline-offset-2 hover:text-ink">Members</Link>. Opening a timeline is recorded.
              </p>
            )}
          </div>
          {!person && (
            <div className="mb-4 flex flex-wrap items-end gap-2">
              <div className="w-full sm:w-52">
                <label htmlFor="audit-type" className="sr-only">
                  Filter entries by type
                </label>
                <Select
                  id="audit-type"
                  value={type}
                  onChange={(event) => {
                    setType(event.target.value);
                    setOutcome(null);
                  }}
                >
                  {filters.map((f) => (
                    <option key={f.value} value={f.value}>
                      {f.label}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label htmlFor="audit-from" className="mb-1 block text-[12px] text-ink-3">From</label>
                <Input id="audit-from" type="date" value={from} max={to || undefined} onChange={(event) => setFrom(event.target.value)} className="w-40" />
              </div>
              <div>
                <label htmlFor="audit-to" className="mb-1 block text-[12px] text-ink-3">To</label>
                <Input id="audit-to" type="date" value={to} min={from || undefined} onChange={(event) => setTo(event.target.value)} className="w-40" />
              </div>
              <form
                role="search"
                className="flex gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  setNeedle(search.trim());
                }}
              >
                <label htmlFor="audit-search" className="sr-only">Search by person or event</label>
                <Input id="audit-search" placeholder="Person or event" value={search} onChange={(event) => setSearch(event.target.value)} className="w-44" />
                <Button type="submit" variant="secondary">Search</Button>
              </form>
              <Button variant="secondary" loading={exporting} onClick={() => void exportCsv()}>
                Export CSV
              </Button>
            </div>
          )}
          {exportError && <div className="mb-3"><ErrorNote message={exportError} /></div>}
          {/* A person's timeline is not reloaded after a verification: opening it is itself an audit event */}
          {person ? (
            <EventFeed key={`person-${person.id}`} path={`/audit/users/${person.id}/`} showActor={false} version={0} brokenSequence={broken} />
          ) : (
            <EventFeed key={`filter-${query}`} path="/audit/" query={query} showActor version={version} brokenSequence={broken} />
          )}
        </section>
      </div>
    </Page>
  );
}
