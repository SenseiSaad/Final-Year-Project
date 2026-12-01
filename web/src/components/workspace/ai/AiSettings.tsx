"use client";

import { Sparkles } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Select, Textarea } from "@/components/ui/Field";
import { useToast } from "@/components/ui/Toast";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/lib/cn";
import { errorMessage, type ModelCatalog } from "@/lib/workspace-api";

import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton, Tag } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

type PolicyRow = {
  id: string;
  label: string;
  data: string;
  data_label: string;
  can_use_cloud: boolean;
  cloud_allowed: boolean;
  runs_on: string;
  model: string;
  cloud: boolean;
  reason: string;
};
type Settings = {
  provider: string;
  model: string;
  allow_cloud: boolean;
  mode: "private" | "cloud";
  priority: string;
  priorities: { id: string; label: string }[];
  cloud_tasks: string[];
  policy: { rows: PolicyRow[]; notes: { tone: "warn" | "info"; text: string }[] };
  cloud_sends_30d: number;
  catalog: ModelCatalog;
};
type Preview = { blocked: boolean; reason: string; provider: string; model: string; cloud: boolean; found: string[] };

const description = "Each job runs on the model that fits it, and every send to a cloud model is recorded.";

/* What each choice changes, per mode. Beta mode sends to Gemini by default; private mode keeps stored documents on a local model. */
const impact: Record<"cloud" | "private", { rows: string[]; cells: Record<string, string[]> }> = {
  cloud: {
    rows: ["Questions about your documents", "Drafts and team room AI", "Text with emails, phone numbers or secrets", "Speed"],
    cells: {
      privacy: [
        "Answered by a local model on the server. The hosted beta has none, so AI answers will not work until one is installed.",
        "Local model only.",
        "Local model only.",
        "As fast as the local model, which depends on the machine.",
      ],
      balanced: [
        "Gemini reads the passages it needs and answers.",
        "Gemini.",
        "Stays on the local model when one is installed.",
        "Fast and good wording.",
      ],
      speed: [
        "Gemini, unless a local model has been answering faster.",
        "Gemini, unless a local model has been faster.",
        "Stays on the local model when one is installed.",
        "Picks whichever model answered quickest lately.",
      ],
    },
  },
  private: {
    rows: ["Questions about your documents", "Drafts and team room AI", "Text with emails, phone numbers or secrets", "Speed"],
    cells: {
      privacy: ["Local model.", "Local model.", "Local model.", "Depends on the machine."],
      balanced: ["Local model, always.", "Gemini when you allow it, for better wording.", "Local model.", "Good wording where cloud is allowed."],
      speed: ["Local model, always.", "Whichever model answered quickest lately.", "Local model.", "Fastest available."],
    },
  },
};

const priorityHelp: Record<string, string> = {
  privacy: "Everything stays on the workspace server. Cloud models are never used.",
  balanced: "Typed text with nothing sensitive goes to the better writer (a cloud model) when allowed. Everything else stays local.",
  speed: "Like Balanced, but the faster model wins, judged by how quickly each has answered recently.",
};

/* Owners and Admins: where each kind of job runs, what may leave the server, and a way to try the rules */
export function AiSettings() {
  const { boot } = useWorkspace();
  if (!boot) {
    return (
      <Page>
        <PageHeader title="AI settings" description={description} />
        <Card className="mt-8 p-2" aria-busy="true">
          <Skeleton className="h-20" />
        </Card>
      </Page>
    );
  }
  if (!boot.capabilities.manage_ai) {
    return (
      <Page>
        <PageHeader title="AI settings" />
        <Card className="mt-8">
          <EmptyState icon={Sparkles} title="AI settings are restricted" text="Your role does not hold the AI settings permission." />
        </Card>
      </Page>
    );
  }
  return <Loaded />;
}

function Loaded() {
  const { request, refresh, boot } = useWorkspace();
  const kind = boot?.workspace.kind ?? "organization";
  const load = useCallback((signal: AbortSignal) => request<Settings>("/ai-settings/", { signal }), [request]);
  const { data, error, reload } = useResource(load);
  return (
    <Page className="max-w-[1320px]">
      <PageHeader title="AI settings" description={description} />
      {error && !data && <div className="mt-8"><ErrorNote message={error} onRetry={reload} /></div>}
      {!data && !error && <Skeleton className="mt-8 h-64 rounded-[16px]" />}
      {data && <Form settings={data} kind={kind} onSaved={() => { reload(); void refresh?.(); }} request={request} />}
    </Page>
  );
}

function Form({ settings, kind, onSaved, request }: { settings: Settings; kind: "solo" | "organization"; onSaved: () => void; request: ReturnType<typeof useWorkspace>["request"] }) {
  const { notify } = useToast();
  const [allowCloud, setAllowCloud] = useState(settings.allow_cloud);
  const [priority, setPriority] = useState(settings.priority);
  const [tasks, setTasks] = useState<string[]>(settings.cloud_tasks);
  const [provider, setProvider] = useState(settings.provider);
  const [model, setModel] = useState(settings.model);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // People pick Auto or a model the company runs; cloud models are only reached through the rules above
  const offered = settings.catalog.providers.filter((p) => p.kind === "local");
  const current = offered.find((p) => p.id === provider);
  const dirty =
    allowCloud !== settings.allow_cloud ||
    priority !== settings.priority ||
    provider !== settings.provider ||
    model !== settings.model ||
    tasks.slice().sort().join() !== settings.cloud_tasks.slice().sort().join();

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await request("/ai-settings/", {
        method: "PATCH",
        json: { allow_cloud: allowCloud, priority, cloud_tasks: tasks, provider: current ? provider : "", model: current ? model : "" },
      });
      notify("AI settings saved");
      onSaved();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  function toggle(id: string, on: boolean) {
    setTasks((now) => (on ? [...new Set([...now, id])] : now.filter((t) => t !== id)));
  }

  return (
    <div className="mt-8 grid gap-6">
      <Explainer settings={settings} kind={kind} />
      {settings.mode === "cloud" && (
        <Card className="p-5 sm:p-6">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-[16px] font-medium">Beta mode</h2>
            <Tag tone="strong">Gemini for everything</Tag>
          </div>
          <p className="mt-2 text-[14px] leading-[22px] text-ink-2">
            During the beta, questions about documents, typed drafts and team rooms with the AI assistant on are all handled by Google Gemini, in real time. A local model is only used if it is installed and you choose privacy first below. Turn cloud models off at the bottom of this page to stop every send.
          </p>
        </Card>
      )}


      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className="grid gap-6">
      <Card className="overflow-hidden">
        <div className="px-5 pb-1 pt-5 sm:px-6 sm:pt-6">
          <h2 className="text-[16px] font-medium">Where each job runs</h2>
          <p className="mt-1 text-[14px] leading-[22px] text-ink-2">
            {settings.mode === "cloud"
              ? "This is where an ordinary request goes right now. If a local model is installed, text that holds an email address, a phone number or confidential subject matter stays on it."
              : "This is where an ordinary request goes right now. Each request is checked as it comes in, so text that holds an email address, a phone number, a password or confidential subject matter stays on the server whatever is switched on here."}
          </p>
        </div>
        <ul className="mt-3 divide-y divide-line border-t border-line">
          {settings.policy.rows.map((row) => (
            <li key={row.id} className="grid gap-3 px-5 py-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:px-6">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-[15px] font-medium">{row.label}</p>
                  <Tag tone={row.cloud ? "strong" : "neutral"}>{row.cloud ? `Cloud · ${row.runs_on}` : `Server · ${row.runs_on}`}</Tag>
                </div>
                <p className="mt-1 text-[13px] leading-[20px] text-ink-3">
                  Reads: {row.data_label.toLowerCase()}. {row.reason}
                </p>
              </div>
              {settings.mode === "cloud" ? (
                <p className="text-[13px] text-ink-3 sm:text-right sm:leading-[24px]">Gemini (beta)</p>
              ) : row.can_use_cloud ? (
                <label className="flex items-center gap-2 text-[14px] sm:justify-end">
                  <input
                    type="checkbox"
                    checked={tasks.includes(row.id)}
                    onChange={(event) => toggle(row.id, event.target.checked)}
                    className="size-4 accent-[var(--ink)]"
                  />
                  Allow a cloud model
                </label>
              ) : (
                <p className="text-[13px] text-ink-3 sm:text-right sm:leading-[24px]">Always on this server</p>
              )}
            </li>
          ))}
        </ul>
        <p className="border-t border-line px-5 py-3 text-[13px] text-ink-3 sm:px-6">
          {settings.cloud_sends_30d === 0 ? "Nothing has been sent to a cloud model in the last 30 days." : `${settings.cloud_sends_30d} sends to a cloud model in the last 30 days.`}{" "}
          Every send is recorded without its text on the{" "}
          <Link href="/workspace/audit" className="underline underline-offset-2 hover:text-ink">
            Activity page
          </Link>
          .
        </p>
      </Card>

      <Tester request={request} dirty={dirty} />
        </div>
        <div className="grid gap-6">
      <Card className="p-5 sm:p-6">
        <h2 className="text-[16px] font-medium">What matters most</h2>
        <div role="radiogroup" aria-label="Priority" className="mt-4 grid gap-3">
          {settings.priorities.map((p) => (
            <button
              key={p.id}
              type="button"
              role="radio"
              aria-checked={priority === p.id}
              onClick={() => setPriority(p.id)}
              className={cn(
                "rounded-[12px] border p-4 text-left transition-colors duration-150",
                priority === p.id ? "border-ink bg-hover" : "border-line-strong hover:border-ink-3",
              )}
            >
              <span className="block text-[15px] font-medium">{p.label}</span>
              <span className="mt-1 block text-[13px] leading-[20px] text-ink-3">{priorityHelp[p.id]}</span>
            </button>
          ))}
        </div>
        <label className="mt-5 flex items-center gap-3 text-[15px]">
          <input
            type="checkbox"
            checked={allowCloud}
            onChange={(event) => setAllowCloud(event.target.checked)}
            className="size-4 accent-[var(--ink)]"
          />
          Allow cloud models in this workspace at all
        </label>
        <p className="mt-1 pl-7 text-[13px] leading-[20px] text-ink-3">Turn this off to keep every job on the workspace server, whatever is switched on above.</p>
      </Card>

      <Card className="p-5 sm:p-6">
        <h2 className="text-[16px] font-medium">Starting model in the chat</h2>
        <p className="mt-1 text-[14px] leading-[22px] text-ink-2">People can still pick another one. Auto is recommended: it applies the rules above.</p>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          <Field htmlFor="ai-provider" label="Model">
            <Select
              id="ai-provider"
              value={provider}
              onChange={(event) => {
                const next = offered.find((p) => p.id === event.target.value);
                setProvider(event.target.value);
                setModel(next?.default_model ?? "");
              }}
            >
              <option value="">Auto (recommended)</option>
              {offered.map((p) => (
                <option key={p.id} value={p.id} disabled={!p.available}>
                  {p.label}
                  {p.available ? "" : " (not available)"}
                </option>
              ))}
            </Select>
          </Field>
          <Field htmlFor="ai-model" label="Version">
            <Select id="ai-model" value={model} onChange={(event) => setModel(event.target.value)} disabled={!current}>
              {(current?.models ?? []).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        {current && !current.available && <p className="mt-3 text-[13px] text-ink-3">{current.note}</p>}
      </Card>

      {settings.policy.notes.length > 0 && (
        <Card className="p-5 sm:p-6">
          <h2 className="text-[16px] font-medium">Worth knowing</h2>
          <ul className="mt-3 grid gap-2">
            {settings.policy.notes.map((note) => (
              <li key={note.text} className="flex gap-3 text-[14px] leading-[22px] text-ink-2">
                <Tag tone={note.tone === "warn" ? "danger" : "neutral"} className="h-fit shrink-0">
                  {note.tone === "warn" ? "Fix" : "Note"}
                </Tag>
                {note.text}
              </li>
            ))}
          </ul>
        </Card>
      )}

        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4">
        <Button loading={busy} disabled={!dirty} onClick={() => void save()}>
          Save settings
        </Button>
        {dirty && <p className="text-[13px] text-ink-3">The table above shows the saved settings until you save.</p>}
        {error && <ErrorNote message={error} />}
      </div>
    </div>
  );
}

/* Type a sentence and see where it would go. Nothing is sent to any model and nothing is stored. */
function Tester({ request, dirty }: { request: ReturnType<typeof useWorkspace>["request"]; dirty: boolean }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<Preview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function check() {
    setBusy(true);
    setError(null);
    try {
      setResult(await request<Preview>("/ai-settings/preview/", { method: "POST", json: { task: "form_draft", text } }));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-medium">Try it</h2>
      <p className="mt-1 text-[14px] leading-[22px] text-ink-2">
        Type something someone might ask for in a form or letter and see where it would go. Nothing is sent to any model.{dirty ? " This uses the saved settings." : ""}
      </p>
      <div className="mt-4">
      <Field htmlFor="route-text" label="Example request">
        <Textarea
          id="route-text"
          rows={2}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
            setResult(null);
          }}
          placeholder="Write a leave letter to my manager for next Friday"
        />
      </Field>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <Button variant="secondary" loading={busy} disabled={!text.trim()} onClick={() => void check()}>
          Check where it goes
        </Button>
        {result && (
          <p className="min-w-0 flex-1 text-[14px] leading-[22px]" role="status">
            <Tag tone={result.cloud ? "strong" : "neutral"} className="mr-2">
              {result.cloud ? `Goes to ${result.provider}` : "Stays on the server"}
            </Tag>
            <span className="text-ink-2">{result.reason}</span>
          </p>
        )}
        {error && <ErrorNote message={error} />}
      </div>
    </Card>
  );
}


/* How to use the page, and what each choice changes. Written for the kind of account looking at it. */
function Explainer({ settings, kind }: { settings: Settings; kind: "solo" | "organization" }) {
  const table = impact[settings.mode];
  const solo = kind === "solo";
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-medium">How this page works</h2>
      <div className="mt-3 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
        <div className="text-[14px] leading-[22px] text-ink-2">
          <p>
            {solo
              ? "This is your personal workspace, so these settings apply to your own questions, drafts and notes. Nobody else is affected."
              : "You are setting this for everyone in the organization. Members cannot change it, and it applies to every question, draft and team room."}
          </p>
          <ol className="mt-3 grid list-decimal gap-1.5 pl-5">
            <li>Pick what matters most: privacy, a balance, or speed.</li>
            <li>Decide whether cloud models may be used at all.</li>
            <li>Type an example under “Try it” to see where it would go. Nothing is sent.</li>
            <li>Save. The table updates and the new rule applies to the next request.</li>
          </ol>
          <p className="mt-3 text-ink-3">
            Documents are always checked as the person asking, so a model only ever sees passages that person may open. Every send to a cloud model is recorded without its text.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] border-collapse text-left text-[13px] leading-[20px]">
            <caption className="sr-only">What each priority changes</caption>
            <thead>
              <tr className="border-b border-line text-ink-3">
                <th scope="col" className="w-[26%] py-2 pr-3 font-normal">When</th>
                {settings.priorities.map((p) => (
                  <th key={p.id} scope="col" className={cn("py-2 pr-3 font-medium text-ink", p.id === settings.priority && "underline decoration-line-strong underline-offset-4")}>
                    {p.label}
                    {p.id === settings.priority && <span className="ml-1.5 font-normal text-ink-3">(current)</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, i) => (
                <tr key={row} className="border-b border-line last:border-b-0 align-top">
                  <th scope="row" className="py-2.5 pr-3 font-normal text-ink-2">{row}</th>
                  {settings.priorities.map((p) => (
                    <td key={p.id} className="py-2.5 pr-3 text-ink-2">{table.cells[p.id]?.[i]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Card>
  );
}
