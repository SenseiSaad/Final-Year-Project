"use client";

import { Sparkles } from "lucide-react";
import { useCallback, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Select } from "@/components/ui/Field";
import { useToast } from "@/components/ui/Toast";
import { useResource } from "@/hooks/useResource";
import { errorMessage, type ModelCatalog } from "@/lib/workspace-api";

import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

type Settings = { provider: string; model: string; allow_cloud: boolean; catalog: ModelCatalog };

const description = "Choose the model people start with, and whether questions may be sent to a cloud service at all.";

/* Owners and Admins: the workspace's default model and the cloud on/off switch */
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
  const { request, refresh } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<Settings>("/ai-settings/", { signal }), [request]);
  const { data, error, reload } = useResource(load);
  return (
    <Page className="max-w-[880px]">
      <PageHeader title="AI settings" description={description} />
      {error && !data && <div className="mt-8"><ErrorNote message={error} onRetry={reload} /></div>}
      {!data && !error && <Skeleton className="mt-8 h-64 rounded-[16px]" />}
      {data && <Form settings={data} onSaved={() => { reload(); void refresh?.(); }} request={request} />}
    </Page>
  );
}

function Form({ settings, onSaved, request }: { settings: Settings; onSaved: () => void; request: ReturnType<typeof useWorkspace>["request"] }) {
  const { notify } = useToast();
  const [allowCloud, setAllowCloud] = useState(settings.allow_cloud);
  const [provider, setProvider] = useState(settings.provider);
  const [model, setModel] = useState(settings.model);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const offered = settings.catalog.providers.filter((p) => allowCloud || p.kind === "local");
  const current = offered.find((p) => p.id === provider);
  const dirty = allowCloud !== settings.allow_cloud || provider !== settings.provider || model !== settings.model;

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await request("/ai-settings/", { method: "PATCH", json: { allow_cloud: allowCloud, provider: current ? provider : "", model: current ? model : "" } });
      notify("AI settings saved");
      onSaved();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-8 grid gap-6">
      <Card className="p-5 sm:p-6">
        <h2 className="text-[16px] font-medium">Cloud models</h2>
        <p className="mt-1 max-w-[40rem] text-[14px] leading-[22px] text-ink-2">
          Gemini and Hosted models are cloud services. Each question and the passages found for it are sent to them. Turn this off to keep every question on the workspace server with the Local model.
        </p>
        <label className="mt-4 flex items-center gap-3 text-[15px]">
          <input
            type="checkbox"
            checked={allowCloud}
            onChange={(event) => {
              setAllowCloud(event.target.checked);
              if (!event.target.checked && settings.catalog.providers.find((p) => p.id === provider)?.kind === "cloud") {
                setProvider("");
                setModel("");
              }
            }}
            className="size-4 accent-[var(--ink)]"
          />
          Allow cloud models in this workspace
        </label>
      </Card>

      <Card className="p-5 sm:p-6">
        <h2 className="text-[16px] font-medium">Default model</h2>
        <p className="mt-1 text-[14px] leading-[22px] text-ink-2">People can still pick another allowed model in the chat. This is the one they start with.</p>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          <Field htmlFor="ai-provider" label="Provider">
            <Select
              id="ai-provider"
              value={provider}
              onChange={(event) => {
                const next = offered.find((p) => p.id === event.target.value);
                setProvider(event.target.value);
                setModel(next?.default_model ?? "");
              }}
            >
              <option value="">Server default</option>
              {offered.map((p) => (
                <option key={p.id} value={p.id} disabled={!p.available}>
                  {p.label}
                  {p.available ? "" : " (not available)"}
                </option>
              ))}
            </Select>
          </Field>
          <Field htmlFor="ai-model" label="Model">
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
        {error && <div className="mt-4"><ErrorNote message={error} /></div>}
        <div className="mt-5">
          <Button loading={busy} disabled={!dirty} onClick={() => void save()}>
            Save settings
          </Button>
        </div>
      </Card>
    </div>
  );
}
