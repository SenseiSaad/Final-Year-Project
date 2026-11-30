"use client";

import { ArrowLeft, ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/lib/cn";
import { API_BASE, ApiError, errorMessage, formatTime, type AttendanceRecord, type AttendanceView as View } from "@/lib/workspace-api";

import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton, Avatar } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function hoursBetween(record: AttendanceRecord, now = Date.now()) {
  const end = record.check_out ? new Date(record.check_out).getTime() : now;
  return Math.max(0, end - new Date(record.check_in).getTime());
}

function formatDuration(ms: number) {
  const minutes = Math.round(ms / 60_000);
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return h ? `${h}h ${String(m).padStart(2, "0")}m` : `${m}m`;
}

function shiftMonth(month: string, delta: number) {
  const [y, m] = month.split("-").map(Number);
  const date = new Date(y!, m! - 1 + delta, 1);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

function monthLabel(month: string) {
  const [y, m] = month.split("-").map(Number);
  return new Date(y!, m! - 1, 1).toLocaleDateString(undefined, { month: "long", year: "numeric" });
}

function dayLabel(day: string) {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(y!, m! - 1, d).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

export function AttendanceView() {
  const { request } = useWorkspace();
  const [month, setMonth] = useState<string | null>(null);
  const [member, setMember] = useState<number | null>(null);
  const load = useCallback(
    (signal: AbortSignal) => {
      const query = new URLSearchParams();
      if (month) query.set("month", month);
      if (member) query.set("member", String(member));
      return request<View>(`/attendance/?${query}`, { signal });
    },
    [request, month, member],
  );
  const resource = useResource(load);
  const data = resource.data;

  return (
    <Page className="grid gap-6">
      <PageHeader title="Attendance" description="Check in when you start and check out when you finish." />
      {resource.error && <ErrorNote message={resource.error} onRetry={resource.reload} />}
      {!data ? (
        !resource.error && (
          <div className="grid gap-4">
            <Skeleton className="h-28" />
            <Skeleton className="h-72" />
          </div>
        )
      ) : (
        <Loaded
          data={data}
          month={month ?? data.month}
          member={member}
          setMonth={setMonth}
          setMember={setMember}
          reload={resource.reload}
          busy={resource.loading}
        />
      )}
    </Page>
  );
}

function Loaded({
  data,
  month,
  member,
  setMonth,
  setMember,
  reload,
  busy,
}: {
  data: View;
  month: string;
  member: number | null;
  setMonth: (month: string) => void;
  setMember: (id: number | null) => void;
  reload: () => void;
  busy: boolean;
}) {
  const viewed = data.people.find((p) => p.id === member);
  const records = [...data.records].sort((a, b) => a.day.localeCompare(b.day));

  return (
    <>
      {!viewed && <TodayCard record={data.mine_today} onDone={reload} />}
      <Standing summary={data.summary} month={month} />
      <section className="grid gap-4" aria-busy={busy}>
        {viewed && (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-[16px] font-medium">{viewed.display_name}</p>
            <Button variant="secondary" size="sm" onClick={() => setMember(null)}>
              <ArrowLeft className="size-4" strokeWidth={1.5} />
              Back to my attendance
            </Button>
          </div>
        )}
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-[16px] font-medium">{monthLabel(month)}</h2>
          <div className="flex gap-1">
            <Button variant="ghost" size="icon" aria-label="Previous month" onClick={() => setMonth(shiftMonth(month, -1))}>
              <ChevronLeft className="size-[18px]" strokeWidth={1.5} />
            </Button>
            <Button variant="ghost" size="icon" aria-label="Next month" onClick={() => setMonth(shiftMonth(month, 1))}>
              <ChevronRight className="size-[18px]" strokeWidth={1.5} />
            </Button>
          </div>
        </div>
        <Calendar month={month} today={data.today} records={records} />
        <Records records={records} />
      </section>
      {data.people.length > 0 && <Team data={data} selected={member} onSelect={setMember} />}
      {data.can_evaluate && !viewed && <Admin month={month} onDone={reload} />}
    </>
  );
}

function TodayCard({ record, onDone }: { record: AttendanceRecord | null; onDone: () => void }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const out = Boolean(record && !record.check_out);
  const scanned = useRef(false);

  // Opening the page from the workplace QR code (?checkin=1) checks the person in once
  useEffect(() => {
    if (scanned.current || record || new URLSearchParams(window.location.search).get("checkin") !== "1") return;
    scanned.current = true;
    window.history.replaceState(null, "", window.location.pathname);
    void act();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [record]);

  async function act() {
    setBusy(true);
    setError(null);
    try {
      await request(out ? "/attendance/check-out/" : "/attendance/check-in/", { method: "POST", json: {} });
      notify(out ? "Checked out" : "Checked in");
      onDone();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const finished = Boolean(record?.check_out);
  const status = !record
    ? "Not checked in"
    : record.check_out
      ? `Checked out at ${formatTime(record.check_out)}`
      : `Checked in at ${formatTime(record.check_in)}`;

  return (
    <Card className="grid gap-4 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <p className="text-[18px] font-medium">{status}</p>
          <p className="mt-1 text-[14px] text-ink-2">
            {record
              ? finished
                ? `Worked ${formatDuration(hoursBetween(record))} today`
                : `In since ${formatTime(record.check_in)}`
              : "Today has no record yet"}
          </p>
        </div>
        {!finished && (
          <Button size="lg" variant="primary" loading={busy} onClick={act} className="w-full sm:w-auto sm:min-w-40">
            {out ? "Check out" : "Check in"}
          </Button>
        )}
      </div>
      {error && <ErrorNote message={error} />}
    </Card>
  );
}

function Calendar({ month, today, records }: { month: string; today: string; records: AttendanceRecord[] }) {
  const [y, m] = month.split("-").map(Number);
  const first = new Date(y!, m! - 1, 1);
  const lead = (first.getDay() + 6) % 7;
  const total = new Date(y!, m!, 0).getDate();
  const byDay = new Map(records.map((r) => [r.day, r]));
  const cells: (number | null)[] = [...Array(lead).fill(null), ...Array.from({ length: total }, (_, i) => i + 1)];

  return (
    <Card className="p-2 sm:p-4">
      <div className="grid grid-cols-7 gap-1 text-center text-[12px] text-ink-3">
        {WEEKDAYS.map((d) => (
          <span key={d} className="py-1">
            {d}
          </span>
        ))}
      </div>
      <div className="mt-1 grid grid-cols-7 gap-1">
        {cells.map((day, i) => {
          if (!day) return <span key={`b${i}`} />;
          const key = `${month}-${String(day).padStart(2, "0")}`;
          const record = byDay.get(key);
          const hours = record ? formatDuration(hoursBetween(record)) : "";
          return (
            <div
              key={key}
              title={record ? `${hours} worked` : undefined}
              className={cn(
                "grid h-12 min-w-0 place-items-center rounded-[8px] border text-[13px] tabular-nums",
                key === today ? "border-ink" : "border-transparent",
                record ? "text-ink" : "text-ink-2",
              )}
            >
              <span>{day}</span>
              <span aria-hidden="true" className={cn("size-1.5 rounded-full", record ? "bg-ink" : "bg-transparent")} />
              {record && <span className="sr-only">Present, {hours} worked</span>}
            </div>
          );
        })}
      </div>
    </Card>
  );
}

function Records({ records }: { records: AttendanceRecord[] }) {
  if (records.length === 0) {
    return (
      <Card>
        <EmptyState title="No records this month" className="py-10" />
      </Card>
    );
  }
  return (
    <Card className="overflow-hidden">
      <table className="w-full table-fixed text-left text-[14px] tabular-nums">
        <thead className="text-[13px] text-ink-3">
          <tr className="border-b border-line">
            <th className="h-10 px-4 font-normal">Date</th>
            <th className="h-10 w-16 font-normal">In</th>
            <th className="h-10 w-16 font-normal">Out</th>
            <th className="h-10 w-20 px-4 text-right font-normal">Hours</th>
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={r.id} className="border-b border-line last:border-0">
              <td className="h-12 truncate px-4">{dayLabel(r.day)}</td>
              <td className="h-12">{formatTime(r.check_in)}</td>
              <td className="h-12">{r.check_out ? formatTime(r.check_out) : "-"}</td>
              <td className="h-12 px-4 text-right">{r.check_out ? formatDuration(hoursBetween(r)) : "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

function Team({ data, selected, onSelect }: { data: View; selected: number | null; onSelect: (id: number) => void }) {
  return (
    <section className="grid gap-3">
      <h2 className="text-[16px] font-medium">Your team today</h2>
      <Card className="overflow-hidden">
        <ul>
          {data.people.map((p) => (
            <li key={p.id} className="border-b border-line last:border-0">
              <button
                type="button"
                aria-pressed={selected === p.id}
                onClick={() => onSelect(p.id)}
                className={cn(
                  "flex h-14 w-full items-center gap-3 px-4 text-left transition-colors duration-150 hover:bg-hover",
                  selected === p.id && "bg-hover",
                )}
              >
                <Avatar name={p.display_name} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[14px]">{p.display_name}</span>
                  <span className="block truncate text-[13px] text-ink-3">{p.role}</span>
                </span>
                <span className={cn("shrink-0 text-[13px] tabular-nums", p.today ? "text-ink" : "text-ink-3")}>
                  {p.today ? `Present at ${formatTime(p.today.check_in)}` : "Not in"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

/* This month's absences and strikes for the person being viewed */
function Standing({ summary, month }: { summary: View["summary"]; month: string }) {
  const n = summary.absent_days.length;
  const frozen = summary.status === "frozen";
  return (
    <Card className="grid gap-4 p-5 sm:grid-cols-3 sm:p-6">
      <div>
        <p className="text-[13px] text-ink-3">Absences in {monthLabel(month)}</p>
        <p className="mt-1 text-[20px] font-medium tabular-nums">{n}</p>
        <p className="mt-0.5 text-[13px] text-ink-3">Business days with no check-in, up to yesterday. {summary.absences_per_strike} or more adds a strike.</p>
      </div>
      <div>
        <p className="text-[13px] text-ink-3">Strikes</p>
        <p className="mt-1 text-[20px] font-medium tabular-nums">
          {summary.strikes} of {summary.strikes_to_freeze}
        </p>
        <p className="mt-0.5 text-[13px] text-ink-3">At {summary.strikes_to_freeze} the account is frozen until an administrator restores it.</p>
      </div>
      <div>
        <p className="text-[13px] text-ink-3">Account</p>
        <p className={cn("mt-1 text-[20px] font-medium", frozen && "text-danger")}>{frozen ? "Frozen" : summary.status === "active" ? "Active" : "Deactivated"}</p>
      </div>
    </Card>
  );
}

type Evaluation = { id: number; name: string; absences: number; strikes: number; strike_added: boolean; frozen: boolean; already_done: boolean };

/* Owners and Admins: the workplace QR code and the monthly strike evaluation */
function Admin({ month, onDone }: { month: string; onDone: () => void }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [qr, setQr] = useState<string | null>(null);
  const [qrError, setQrError] = useState<string | null>(null);
  const [results, setResults] = useState<Evaluation[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let url: string | null = null;
    let live = true;
    fetch(`${API_BASE}/api/workspace/attendance/qr/`, { credentials: "include", headers: { "X-Requested-With": "docutrust" } })
      .then((response) => (response.ok ? response.blob() : Promise.reject(new ApiError("The QR code could not be made.", response.status))))
      .then((blob) => {
        if (!live) return;
        url = URL.createObjectURL(blob);
        setQr(url);
      })
      .catch((failure) => live && setQrError(errorMessage(failure)));
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, []);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const result = await request<{ results: Evaluation[] }>("/attendance/evaluate/", { method: "POST", json: { month } });
      setResults(result.results);
      const added = result.results.filter((r) => r.strike_added).length;
      notify(added ? `${added} ${added === 1 ? "strike" : "strikes"} added` : "No strikes this month");
      onDone();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,260px)_minmax(0,1fr)]">
      <Card className="p-5">
        <h2 className="text-[16px] font-medium">Workplace QR code</h2>
        <p className="mt-1 text-[13px] leading-[20px] text-ink-2">Print it and put it up. Opening it while signed in checks the person in.</p>
        {qr ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={qr} alt="QR code that opens the attendance page and checks in" className="mt-4 size-44 rounded-[8px] bg-white p-2" />
        ) : qrError ? (
          <div className="mt-4"><ErrorNote message={qrError} /></div>
        ) : (
          <Skeleton className="mt-4 size-44" />
        )}
      </Card>
      <Card className="p-5">
        <h2 className="text-[16px] font-medium">Monthly evaluation</h2>
        <p className="mt-1 max-w-[40rem] text-[13px] leading-[20px] text-ink-2">
          Counts each member&apos;s absences for {monthLabel(month)}. Three or more adds a strike, and three strikes freeze the account. Running the same month again changes nothing. Owners are never struck.
        </p>
        <div className="mt-4">
          <Button loading={busy} onClick={() => void run()}>
            Run evaluation for {monthLabel(month)}
          </Button>
        </div>
        {error && <div className="mt-3"><ErrorNote message={error} /></div>}
        {results && (
          <table className="mt-4 w-full text-left text-[14px]">
            <caption className="sr-only">Evaluation results</caption>
            <thead>
              <tr className="h-9 border-b border-line text-[13px] text-ink-3">
                <th scope="col" className="font-normal">Member</th>
                <th scope="col" className="text-right font-normal">Absences</th>
                <th scope="col" className="text-right font-normal">Strikes</th>
                <th scope="col" className="pl-4 font-normal">Result</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.id} className="h-10 border-b border-line last:border-0">
                  <td className="truncate pr-3">{r.name}</td>
                  <td className="text-right tabular-nums">{r.absences}</td>
                  <td className="text-right tabular-nums">{r.strikes}</td>
                  <td className="pl-4 text-ink-2">{r.frozen ? "Frozen" : r.strike_added ? "Strike added" : r.already_done ? "Already evaluated" : "None"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
