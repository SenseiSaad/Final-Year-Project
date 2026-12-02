"use client";

import { Download } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { useToast } from "@/components/ui/Toast";
import { useResource } from "@/hooks/useResource";
import { downloadFromApi, errorMessage, type Account } from "@/lib/workspace-api";

import { Card, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";
import { WorkspaceCard } from "./WorkspaceCard";

type Editable = Pick<Account, "display_name" | "email" | "phone" | "designation" | "employee_id" | "address">;

const toEditable = (a: Account): Editable => ({
  display_name: a.display_name,
  email: a.email,
  phone: a.phone,
  designation: a.designation,
  employee_id: a.employee_id,
  address: a.address,
});

export function AccountView() {
  const { request } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<{ account: Account }>("/account/", { signal }).then((d) => d.account), [request]);
  const resource = useResource(load);

  return (
    <Page className="grid gap-6">
      <PageHeader title="Account" description="Your details and your data." />
      {resource.error && <ErrorNote message={resource.error} onRetry={resource.reload} />}
      {!resource.data ? (
        !resource.error && <Skeleton className="h-96" />
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
          <Profile account={resource.data} onSaved={(account) => resource.setData(() => account)} />
          <div className="grid gap-6">
            <WorkspaceCard />
            <YourData />
          </div>
        </div>
      )}
    </Page>
  );
}

function Profile({ account, onSaved }: { account: Account; onSaved: (account: Account) => void }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [form, setForm] = useState<Editable>(() => toEditable(account));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const base = toEditable(account);
  const dirty = (Object.keys(base) as (keyof Editable)[]).some((k) => form[k] !== base[k]);
  const set = (key: keyof Editable) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const { account: next } = await request<{ account: Account }>("/account/", { method: "PATCH", json: form });
      onSaved(next);
      setForm(toEditable(next));
      notify("Saved");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const facts: [string, string][] = [
    ["Username", account.username],
    ["Role", account.role],
    ["Department", account.department],
    ["Reports to", account.reports_to],
    ["Joined", account.joined ? new Date(account.joined).toLocaleDateString(undefined, { dateStyle: "medium" }) : ""],
  ];

  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-medium">Profile</h2>
      <p className="mt-1 text-[14px] leading-[22px] text-ink-2">These details fill in your forms and letters.</p>
      <form onSubmit={save} className="mt-6 grid gap-5">
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <Field htmlFor="acc-name" label="Name">
            <Input id="acc-name" value={form.display_name} onChange={set("display_name")} autoComplete="name" />
          </Field>
          <Field htmlFor="acc-email" label="Contact email" hint="Not used to sign in">
            <Input id="acc-email" type="email" value={form.email} onChange={set("email")} autoComplete="email" />
          </Field>
          <Field htmlFor="acc-phone" label="Phone">
            <Input id="acc-phone" type="tel" value={form.phone} onChange={set("phone")} autoComplete="tel" />
          </Field>
          <Field htmlFor="acc-designation" label="Designation">
            <Input id="acc-designation" value={form.designation} onChange={set("designation")} />
          </Field>
          <Field htmlFor="acc-employee" label="Employee id">
            <Input id="acc-employee" value={form.employee_id} onChange={set("employee_id")} />
          </Field>
        </div>
        <Field htmlFor="acc-address" label="Address">
          <Textarea id="acc-address" value={form.address} onChange={set("address")} autoComplete="street-address" />
        </Field>
        {error && <ErrorNote message={error} />}
        <div>
          <Button type="submit" loading={saving} disabled={!dirty}>
            Save
          </Button>
        </div>
      </form>
      <dl className="mt-6 grid grid-cols-1 gap-x-6 gap-y-4 border-t border-line pt-6 sm:grid-cols-2">
        {facts.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="text-[13px] text-ink-3">{label}</dt>
            <dd className="mt-0.5 truncate text-[14px]">{value || "-"}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

function YourData() {
  const { persona } = useWorkspace();
  const { notify } = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      await downloadFromApi("/account/export/", "docutrust-export.json", persona);
    } catch (e) {
      const message = errorMessage(e);
      setError(message);
      notify(message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-5 sm:p-6">
      <h2 className="text-[16px] font-medium">Your data</h2>
      <p className="mt-1 max-w-[40rem] text-[14px] leading-[22px] text-ink-2">
        One JSON file with your profile, notes, chats, the list of documents you can open and your attendance.
      </p>
      {error && (
        <div className="mt-4">
          <ErrorNote message={error} />
        </div>
      )}
      <div className="mt-5">
        <Button variant="secondary" loading={busy} onClick={download}>
          <Download className="size-[18px]" strokeWidth={1.5} />
          Download my data
        </Button>
      </div>
    </Card>
  );
}
