"use client";

import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { useToast } from "@/components/ui/Toast";
import { errorMessage, type FormTemplate, type Letterhead } from "@/lib/workspace-api";

import { Card, ConfirmModal } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

const GROUPS = ["Company", "HR", "Finance", "Legal", "Admin"];

/* For people who may manage templates: the company's own wording and the letterhead */
export function CompanyTemplates({ templates, letterhead, onChanged }: { templates: FormTemplate[]; letterhead: Letterhead; onChanged: () => void }) {
  const mine = templates.filter((t) => t.custom);
  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <TemplateEditor mine={mine} onChanged={onChanged} />
      <LetterheadEditor letterhead={letterhead} onChanged={onChanged} />
    </div>
  );
}

function TemplateEditor({ mine, onChanged }: { mine: FormTemplate[]; onChanged: () => void }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [editing, setEditing] = useState<FormTemplate | "new" | null>(null);
  const [name, setName] = useState("");
  const [group, setGroup] = useState("Company");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [removing, setRemoving] = useState<FormTemplate | null>(null);

  function open(template: FormTemplate | "new") {
    setEditing(template);
    setName(template === "new" ? "" : template.name);
    setGroup(template === "new" ? "Company" : template.group);
    setText(template === "new" ? "" : template.body ?? "");
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!editing) return;
    setBusy(true);
    try {
      const path = editing === "new" ? "/forms/custom/" : `/forms/custom/${editing.id.split(":")[1]}/`;
      await request(path, { method: editing === "new" ? "POST" : "PATCH", json: { name, group, body: text } });
      notify("Template saved");
      setEditing(null);
      onChanged();
    } catch (e) {
      notify(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!removing) return;
    setBusy(true);
    try {
      await request(`/forms/custom/${removing.id.split(":")[1]}/`, { method: "DELETE" });
      notify("Template removed");
      setRemoving(null);
      onChanged();
    } catch (e) {
      notify(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-[16px] font-medium">Company templates</h3>
          <p className="mt-1 text-[14px] leading-[22px] text-ink-2">Save your approved wording once. Everyone then uses it. Write blanks in curly brackets, for example {"{client_name}"}.</p>
        </div>
        {!editing && (
          <Button variant="secondary" size="sm" onClick={() => open("new")}>
            <Plus className="size-4" strokeWidth={1.5} />
            New
          </Button>
        )}
      </div>

      {editing ? (
        <form onSubmit={(e) => void save(e)} className="mt-5 grid gap-4">
          <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_160px]">
            <Field htmlFor="ct-name" label="Name">
              <Input id="ct-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required />
            </Field>
            <Field htmlFor="ct-group" label="Group">
              <Select id="ct-group" value={group} onChange={(e) => setGroup(e.target.value)}>
                {GROUPS.map((g) => (
                  <option key={g}>{g}</option>
                ))}
              </Select>
            </Field>
          </div>
          <Field htmlFor="ct-body" label="Wording" hint="Known: {name} {designation} {department} {employee_id} {phone} {email} {org} {date}">
            <Textarea id="ct-body" value={text} onChange={(e) => setText(e.target.value)} className="min-h-56 font-mono text-[14px]" maxLength={6000} required />
          </Field>
          <div className="flex gap-2">
            <Button type="submit" loading={busy}>
              Save template
            </Button>
            <Button variant="ghost" onClick={() => setEditing(null)}>
              Cancel
            </Button>
          </div>
        </form>
      ) : mine.length === 0 ? (
        <p className="mt-5 text-[14px] text-ink-3">No company templates yet.</p>
      ) : (
        <ul className="mt-5 divide-y divide-line">
          {mine.map((t) => (
            <li key={t.id} className="flex min-h-12 items-center justify-between gap-3 py-2">
              <span className="min-w-0 truncate text-[14px]">{t.name}</span>
              <span className="flex shrink-0 gap-1">
                <Button variant="ghost" size="icon" aria-label={`Edit ${t.name}`} onClick={() => open(t)}>
                  <Pencil className="size-4" strokeWidth={1.5} />
                </Button>
                <Button variant="ghost" size="icon" aria-label={`Remove ${t.name}`} onClick={() => setRemoving(t)}>
                  <Trash2 className="size-4" strokeWidth={1.5} />
                </Button>
              </span>
            </li>
          ))}
        </ul>
      )}

      <ConfirmModal
        open={Boolean(removing)}
        title="Remove this template?"
        text={`“${removing?.name ?? ""}” will no longer be available to your team. Letters already written are not changed.`}
        confirmLabel="Remove"
        busy={busy}
        onConfirm={() => void remove()}
        onClose={() => setRemoving(null)}
      />
    </Card>
  );
}

function LetterheadEditor({ letterhead, onChanged }: { letterhead: Letterhead; onChanged: () => void }) {
  const { request } = useWorkspace();
  const { notify } = useToast();
  const [name, setName] = useState(letterhead.name);
  const [address, setAddress] = useState(letterhead.address);
  const [footer, setFooter] = useState(letterhead.footer);
  const [busy, setBusy] = useState(false);

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await request("/forms/letterhead/", { method: "PATCH", json: { name, address, footer } });
      notify("Letterhead saved");
      onChanged();
    } catch (e) {
      notify(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-6">
      <h3 className="text-[16px] font-medium">Letterhead</h3>
      <p className="mt-1 text-[14px] leading-[22px] text-ink-2">Printed at the top and bottom of every letter and .docx. Emails do not use it.</p>
      <form onSubmit={(e) => void save(e)} className="mt-5 grid gap-4">
        <Field htmlFor="lh-name" label="Company name" hint="Also used as the company in letters">
          <Input id="lh-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />
        </Field>
        <Field htmlFor="lh-address" label="Address and contact line">
          <Input id="lh-address" value={address} onChange={(e) => setAddress(e.target.value)} maxLength={200} placeholder="Lahore | 042 000 0000 | hello@company.pk" />
        </Field>
        <Field htmlFor="lh-footer" label="Footer">
          <Input id="lh-footer" value={footer} onChange={(e) => setFooter(e.target.value)} maxLength={200} />
        </Field>
        <div>
          <Button type="submit" loading={busy}>
            Save letterhead
          </Button>
        </div>
      </form>
    </Card>
  );
}
