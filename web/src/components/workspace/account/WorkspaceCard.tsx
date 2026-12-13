"use client";

import { Download } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";

import { useTransitionRouter } from "@/components/motion/TransitionProvider";
import HoldButton from "@/components/kokonutui/hold-button";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useResource } from "@/hooks/useResource";
import { downloadFromApi, errorMessage } from "@/lib/workspace-api";

import { Card, ErrorNote, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

type Settings = {
  name: string;
  kind: "solo" | "organization";
  website: string;
  expected_size: number | null;
  is_protected: boolean;
  can_manage: boolean;
  company_code: string | null;
};

/* The workspace's own details. Everyone can read them; the Owner edits them and can delete the workspace. */
export function WorkspaceCard() {
  const { request } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<Settings>("/settings/", { signal }), [request]);
  const { data, error, reload } = useResource(load);

  if (error && !data) return <ErrorNote message={error} onRetry={reload} />;
  if (!data) return <Skeleton className="h-56 rounded-[16px]" />;
  return (
    <>
      <Details settings={data} onSaved={reload} />
      {data.can_manage && !data.is_protected && <DangerZone settings={data} />}
    </>
  );
}

/* The code other companies type to share a document with this one */
function CompanyCode({ code }: { code: string }) {
  const { notify } = useToast();
  return (
    <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-[12px] border border-line-strong p-4">
      <div className="min-w-0 flex-1">
        <p className="text-[14px] font-medium">Company code</p>
        <p className="mt-0.5 text-[13px] leading-[20px] text-ink-3">Give this to another company so they can share a document with yours. It identifies the company only; it grants no access by itself.</p>
      </div>
      <code className="rounded-[8px] bg-raised px-3 py-1.5 font-mono text-[15px] tracking-wide" aria-label={`Company code ${code}`}>
        {code}
      </code>
      <Button
        variant="secondary"
        size="sm"
        onClick={() => {
          void navigator.clipboard?.writeText(code).then(() => notify("Company code copied"));
        }}
      >
        Copy
      </Button>
    </div>
  );
}

function Details({ settings, onSaved }: { settings: Settings; onSaved: () => void }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [form, setForm] = useState({ name: settings.name, website: settings.website, expected_size: settings.expected_size?.toString() ?? "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const editable = settings.can_manage;
  const dirty = form.name !== settings.name || form.website !== settings.website || form.expected_size !== (settings.expected_size?.toString() ?? "");
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await request("/settings/", { method: "PATCH", json: form });
      notify("Workspace details saved");
      onSaved();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-medium">{settings.kind === "organization" ? "Organization" : "Workspace"}</h2>
      <p className="mt-1 text-[14px] leading-[22px] text-ink-2">{editable ? "Shown to everyone in the workspace. Only the Owner can change it." : "Only the Owner can change these details."}</p>
      {settings.company_code && <CompanyCode code={settings.company_code} />}
      <form onSubmit={save} className="mt-6 grid gap-5">
        <Field htmlFor="ws-name" label={settings.kind === "organization" ? "Organization name" : "Workspace name"}>
          <Input id="ws-name" value={form.name} onChange={set("name")} disabled={!editable} />
        </Field>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <Field htmlFor="ws-site" label="Company website" hint="Optional">
            <Input id="ws-site" inputMode="url" placeholder="example.com" value={form.website} onChange={set("website")} disabled={!editable} />
          </Field>
          <Field htmlFor="ws-size" label="Number of users" hint="Optional">
            <Input id="ws-size" inputMode="numeric" value={form.expected_size} onChange={set("expected_size")} disabled={!editable} />
          </Field>
        </div>
        {error && <ErrorNote message={error} />}
        {editable && (
          <div>
            <Button type="submit" loading={busy} disabled={!dirty}>
              Save details
            </Button>
          </div>
        )}
      </form>
    </Card>
  );
}

function DangerZone({ settings }: { settings: Settings }) {
  const { request } = useWorkspace();
  const { go } = useTransitionRouter();
  const [open, setOpen] = useState(false);
  const [confirmName, setConfirmName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  async function remove(e?: FormEvent) {
    e?.preventDefault();
    if (busy || confirmName !== settings.name || !password) return;
    setBusy(true);
    setError(null);
    try {
      await request("/settings/", { method: "DELETE", json: { confirm_name: confirmName, password } });
      go("/", { replace: true });
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  return (
    <Card className="border-danger/40 p-5 sm:p-6">
      <h2 className="text-[16px] font-medium">Delete workspace</h2>
      <p className="mt-1 max-w-[40rem] text-[14px] leading-[22px] text-ink-2">
        Permanently removes this workspace, every document, chat, message, note and the accounts of everyone in it. This cannot be undone.
      </p>
      <div className="mt-5 flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => downloadFromApi("/account/export/", "my-data.json", "").catch((x) => setExportError(errorMessage(x)))}>
          <Download className="size-4" strokeWidth={1.5} />
          Export my data first
        </Button>
        <Button variant="danger" onClick={() => setOpen(true)}>
          Delete workspace
        </Button>
      </div>
      {exportError && <div className="mt-3"><ErrorNote message={exportError} /></div>}
      <Modal open={open} onClose={() => !busy && setOpen(false)} label="Delete workspace" className="top-[14vh] mt-0 w-[min(460px,calc(100vw-24px))]">
        <form onSubmit={(e) => e.preventDefault()} className="rounded-[18px] border border-line-strong bg-surface p-6 shadow-window">
          <h2 className="text-[18px] font-medium">Delete “{settings.name}”?</h2>
          <p className="mt-2 text-[14px] leading-[22px] text-ink-2">Everything in it is deleted for everyone, and nobody can sign in to it again. Type the workspace name and your password to confirm.</p>
          <div className="mt-5 grid gap-4">
            <Field htmlFor="del-name" label="Workspace name">
              <Input id="del-name" value={confirmName} onChange={(e) => setConfirmName(e.target.value)} autoComplete="off" />
            </Field>
            <Field htmlFor="del-pw" label="Your password">
              <Input id="del-pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
            </Field>
            {error && <ErrorNote message={error} />}
          </div>
          <div className="mt-6 flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setOpen(false)} disabled={busy}>
              Cancel
            </Button>
            <HoldButton variant="red" disabled={busy || confirmName !== settings.name || !password} holdingLabel="Keep holding" completeLabel="Deleted" onHoldComplete={() => void remove()}>
              Hold to delete everything
            </HoldButton>
          </div>
        </form>
      </Modal>
    </Card>
  );
}
