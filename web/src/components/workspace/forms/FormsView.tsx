"use client";

import { useCallback, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { useToast } from "@/components/ui/Toast";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/lib/cn";
import { errorMessage, type Bootstrap, type FormDraft, type FormTemplate, type ModelCatalog } from "@/lib/workspace-api";

import { ModelPicker, type Choice } from "../chat/ModelPicker";
import { Card, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";
import { DraftActions } from "./DraftActions";

type Profile = { name: string; designation: string; department: string; employee_id: string; email: string; phone: string; address: string; org: string; date: string };
type Payload = { templates: FormTemplate[]; profile: Profile };

const STORAGE_KEY = "docutrust.model";
const LONG = /reason|message|details|description/i;

function readChoice(models: ModelCatalog): Choice {
  try {
    const stored = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "null") as Choice | null;
    const info = models.providers.find((p) => p.id === stored?.provider);
    if (stored && info?.available && info.models.includes(stored.model)) return stored;
  } catch {
    /* ignore unreadable storage */
  }
  return models.selected;
}

export function FormsView() {
  const { request, boot } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<Payload>("/forms/templates/", { signal }), [request]);
  const resource = useResource(load);

  return (
    <Page>
      <PageHeader title="Forms and letters" description="Pick a template, fill in the details and get a finished draft you can copy or download." />
      <div className="mt-8">
        {resource.error && !resource.data ? (
          <ErrorNote message={resource.error} onRetry={resource.reload} />
        ) : !resource.data || !boot ? (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2" aria-busy="true">
            <Skeleton className="h-96" />
            <Skeleton className="h-96" />
          </div>
        ) : (
          <FormsScreen data={resource.data} boot={boot} />
        )}
      </div>
    </Page>
  );
}

function FormsScreen({ data, boot }: { data: Payload; boot: Bootstrap }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [templateId, setTemplateId] = useState(data.templates[0]?.id ?? "");
  const [values, setValues] = useState<Record<string, string>>({});
  const [choice, setChoice] = useState<Choice>(() => readChoice(boot.models));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<FormDraft | null>(null);

  const template = data.templates.find((t) => t.id === templateId);
  const profile = data.profile;
  const summary = [profile.name, profile.designation, profile.department, profile.employee_id && `ID ${profile.employee_id}`, profile.phone].filter(Boolean).join(" · ");

  function pick(id: string) {
    setTemplateId(id);
    setValues({});
    setError(null);
    setDraft(null);
  }

  function updateChoice(next: Choice) {
    setChoice(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      /* storage unavailable */
    }
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!template || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await request<FormDraft>("/forms/generate/", { method: "POST", json: { template: template.id, values, provider: choice.provider, model: choice.model } });
      setDraft(result);
    } catch (e) {
      setError(errorMessage(e));
      notify(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <form onSubmit={(e) => void submit(e)} className="grid min-w-0 content-start gap-6">
        <div>
          <h2 className="text-[16px] font-medium">Template</h2>
          <ul className="mt-3 grid grid-cols-1 gap-2" aria-label="Templates">
            {data.templates.map((t) => (
              <li key={t.id}>
                <button
                  type="button"
                  aria-pressed={t.id === templateId}
                  onClick={() => pick(t.id)}
                  className={cn(
                    "flex min-h-11 w-full items-center justify-between gap-3 rounded-[10px] border px-4 py-2 text-left text-[14px] transition-colors duration-150",
                    t.id === templateId ? "border-ink bg-hover" : "border-line-strong hover:bg-hover",
                  )}
                >
                  <span className="min-w-0 truncate">{t.name}</span>
                  <span className="shrink-0 text-[13px] text-ink-3">{t.kind}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>

        {template && (
          <div className="grid gap-4">
            <h2 className="text-[16px] font-medium">Details</h2>
            {template.fields.map((field) => {
              const id = `form-${template.id}-${field.key}`;
              const long = LONG.test(field.key);
              const props = {
                id,
                value: values[field.key] ?? "",
                required: field.required,
                onChange: (e: React.ChangeEvent<HTMLInputElement & HTMLTextAreaElement>) => setValues((v) => ({ ...v, [field.key]: e.target.value })),
              };
              return (
                <Field key={id} htmlFor={id} label={field.label} hint={field.hint || undefined}>
                  {long ? <Textarea {...props} /> : <Input {...props} />}
                </Field>
              );
            })}
          </div>
        )}

        <p className="text-[13px] leading-[20px] text-ink-2">
          <span className="text-ink-3">From your profile: </span>
          {summary || "nothing filled in yet"}.{" "}
          <TransitionLink href="/workspace/account" className="text-ink underline underline-offset-2">
            Edit
          </TransitionLink>
        </p>

        <ModelPicker models={boot.models} value={choice} onChange={updateChoice} />

        <div>
          <Button type="submit" size="lg" loading={busy} disabled={!template}>
            Write it
          </Button>
        </div>
      </form>

      <div className="min-w-0" aria-live="polite">
        {error && <ErrorNote message={error} />}
        {draft ? (
          <div className="grid gap-4">
            <h2 className="break-words text-[16px] font-medium">{draft.title}</h2>
            {!draft.ai && <p className="text-[13px] text-ink-3">Filled from the template. The model was not used.</p>}
            <Card className="p-5">
              <div className="whitespace-pre-wrap break-words font-sans text-[15px] leading-[24px] text-ink">{draft.text}</div>
            </Card>
            <DraftActions title={draft.title} text={draft.text} />
          </div>
        ) : (
          !error && <p className="text-[14px] leading-[22px] text-ink-3">Your draft appears here.</p>
        )}
      </div>
    </div>
  );
}
