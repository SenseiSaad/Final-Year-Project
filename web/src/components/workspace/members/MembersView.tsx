"use client";

import { useEffect, useId, useMemo, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { SuffixInput } from "@/components/ui/SuffixInput";
import { Field, Input, Select } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { errorMessage, type Invite, type Member } from "@/lib/workspace-api";

import { Card, ErrorNote, Page, PageHeader, Tag } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

/*
  Plain member administration: invite people, create accounts with a temporary password,
  change a role or department, deactivate. The server enforces every rule (rank, department
  scope, the single Owner); this page only hides what the person could not do anyway.
*/
export function MembersView() {
  const { boot, request } = useWorkspace();
  const { notify } = useToast();
  const [members, setMembers] = useState<Member[]>([]);
  const [invites, setInvites] = useState<Invite[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<"invite" | "create" | null>(null);
  const [issued, setIssued] = useState<{ label: string; secret: string } | null>(null);
  const [pausing, setPausing] = useState<Member | null>(null);
  const [reason, setReason] = useState("");
  const [pauseBusy, setPauseBusy] = useState(false);

  const perms = boot?.user.role.permissions ?? [];
  const full = perms.includes("*") || perms.includes("users.manage");
  const myRank = boot?.roles.find((r) => r.code === boot.user.role.code)?.rank ?? 0;
  const assignable = useMemo(() => (boot?.roles ?? []).filter((r) => r.rank < myRank && r.code !== "owner"), [boot, myRank]);
  const departments = boot?.departments ?? [];
  const domain = boot?.workspace.domain ?? "vercel.app";

  const [tick, setTick] = useState(0);
  const load = () => setTick((value) => value + 1);
  const canInvite = boot?.capabilities.invite_members;

  useEffect(() => {
    let live = true;
    Promise.all([
      request<{ members: Member[] }>("/members/"),
      canInvite ? request<{ invites: Invite[] }>("/invites/") : Promise.resolve({ invites: [] as Invite[] }),
    ]).then(
      ([m, i]) => {
        if (!live) return;
        setMembers(m.members);
        setInvites(i.invites);
        setError(null);
      },
      (failure: unknown) => live && setError(errorMessage(failure)),
    );
    return () => {
      live = false;
    };
  }, [request, canInvite, tick]);

  async function act(run: () => Promise<unknown>, done: string) {
    try {
      await run();
      notify(done);
      load();
    } catch (failure) {
      notify(errorMessage(failure), "error");
    }
  }

  async function confirmPause() {
    if (!pausing) return;
    setPauseBusy(true);
    await act(() => request(`/members/${pausing.id}/deactivate/`, { method: "POST", json: { reason: reason.trim() } }), `${pausing.display_name} is paused`);
    setPauseBusy(false);
    setPausing(null);
    setReason("");
  }

  const canChange = (m: Member) => m.role.code !== "owner" && m.id !== boot?.user.id && (boot?.roles.find((r) => r.code === m.role.code)?.rank ?? 99) < myRank;

  return (
    <Page>
      <PageHeader
        title="Members"
        description={`People in ${boot?.workspace.name ?? "this workspace"}. Higher roles can manage lower ones, never the other way round.`}
        actions={
          <div className="flex gap-2">
            {boot?.capabilities.invite_members && <Button variant="secondary" onClick={() => setPanel(panel === "invite" ? null : "invite")}>Invite someone</Button>}
            {full && <Button onClick={() => setPanel(panel === "create" ? null : "create")}>Create account</Button>}
          </div>
        }
      />
      {error && <ErrorNote message={error} onRetry={load} />}

      {issued && (
        <Card className="mb-6 grid gap-2 p-5">
          <p className="text-[14px] text-ink-2">{issued.label} It is shown once. Copy it now.</p>
          <div className="flex items-center gap-2">
            <code className="min-w-0 flex-1 break-all rounded-[8px] border border-line-strong px-3 py-2 text-[13px]">{issued.secret}</code>
            <Button variant="secondary" size="sm" onClick={() => void navigator.clipboard.writeText(issued.secret).then(() => notify("Copied"))}>Copy</Button>
            <Button variant="ghost" size="sm" onClick={() => setIssued(null)}>Done</Button>
          </div>
        </Card>
      )}

      {panel === "invite" && (
        <Card className="mb-6 p-5">
          <InviteForm
            roles={assignable.map((r) => ({ code: r.code, name: r.name }))}
            departments={departments}
            domain={domain}
            onSubmit={(json) =>
              act(async () => {
                const data = await request<{ invite_url: string }>("/invites/", { method: "POST", json });
                setIssued({ label: `Send this link to ${String(json.username)}@${domain}. They choose their name and password on it.`, secret: data.invite_url });
                setPanel(null);
              }, "Invitation created")
            }
          />
        </Card>
      )}
      {panel === "create" && full && (
        <Card className="mb-6 p-5">
          <CreateForm
            roles={assignable.map((r) => ({ code: r.code, name: r.name }))}
            departments={departments}
            domain={domain}
            onSubmit={(json) =>
              act(async () => {
                const data = await request<{ temp_password: string }>("/members/", { method: "POST", json });
                setIssued({ label: `Their username is ${String(json.username)}@${domain}. Give them this temporary password. They must change it at first sign-in.`, secret: data.temp_password });
                setPanel(null);
              }, "Account created")
            }
          />
        </Card>
      )}

      <div className="overflow-x-auto rounded-[14px] border border-line-strong">
        <table className="w-full min-w-[720px] text-left text-[14px]">
          <thead className="border-b border-line text-[13px] text-ink-3">
            <tr>
              <th className="px-4 py-3 font-normal">Person</th>
              <th className="px-4 py-3 font-normal">Role</th>
              <th className="px-4 py-3 font-normal">Department</th>
              <th className="px-4 py-3 font-normal">Status</th>
              <th className="px-4 py-3 font-normal"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {members.map((m) => {
              const editable = canChange(m);
              return (
                <tr key={m.id} className="border-b border-line last:border-0">
                  <td className="px-4 py-3">
                    <p className="font-medium">{m.display_name}</p>
                    <p className="text-[13px] text-ink-3">{m.email}</p>
                  </td>
                  <td className="px-4 py-3">
                    {editable ? (
                      <Select aria-label={`Role of ${m.display_name}`} className="h-9 text-[14px]" value={m.role.code} onChange={(e) => void act(() => request(`/members/${m.id}/`, { method: "PATCH", json: { role: e.target.value } }), "Role changed")}>
                        {[...assignable.map((r) => ({ code: r.code, name: r.name })), ...(assignable.some((r) => r.code === m.role.code) ? [] : [{ code: m.role.code, name: m.role.name }])].map((r) => (
                          <option key={r.code} value={r.code}>{r.name}</option>
                        ))}
                      </Select>
                    ) : (
                      <Tag>{m.role.name}</Tag>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {editable ? (
                      <Select aria-label={`Department of ${m.display_name}`} className="h-9 text-[14px]" value={m.department?.id ?? ""} onChange={(e) => void act(() => request(`/members/${m.id}/`, { method: "PATCH", json: { department_id: e.target.value ? Number(e.target.value) : null } }), "Department changed")}>
                        <option value="">None</option>
                        {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                      </Select>
                    ) : (
                      <span className="text-ink-2">{m.department?.name ?? "None"}</span>
                    )}
                  </td>
                  <td className="px-4 py-3">{m.status === "active" ? <Tag>Active</Tag> : <Tag tone="danger">{m.status === "frozen" ? "Frozen" : "Paused"}</Tag>}</td>
                  <td className="px-4 py-3 text-right">
                    {editable && (
                      <Button
                        variant={m.status === "active" ? "danger" : "secondary"}
                        size="sm"
                        onClick={() =>
                          m.status === "active"
                            ? setPausing(m)
                            : void act(() => request(`/members/${m.id}/reactivate/`, { method: "POST", json: {} }), `${m.display_name} can sign in again`)
                        }
                      >
                        {m.status === "active" ? "Pause access" : "Restore access"}
                      </Button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {invites.length > 0 && (
        <section className="mt-10" aria-labelledby="invites-title">
          <h2 id="invites-title" className="mb-3 text-[18px] font-medium">Invitations</h2>
          <ul className="divide-y divide-line rounded-[14px] border border-line-strong">
            {invites.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center gap-3 px-4 py-3 text-[14px]">
                <span className="min-w-0 flex-1 truncate">{i.username}</span>
                <span className="text-ink-3">{i.role.name}{i.department ? ` · ${i.department.name}` : ""}</span>
                <Tag tone={i.state === "pending" ? "strong" : "neutral"}>{i.state}</Tag>
                {i.state === "pending" && (
                  <Button variant="ghost" size="sm" onClick={() => void act(() => request(`/invites/${i.id}/revoke/`, { method: "POST", json: {} }), "Invitation revoked")}>Revoke</Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Modal open={pausing !== null} onClose={() => (pauseBusy ? undefined : setPausing(null))} label="Pause access" className="top-[18vh] mt-0 w-[min(460px,calc(100vw-24px))]">
        <div className="rounded-[18px] border border-line-strong bg-surface p-6 shadow-window">
          <h2 className="text-[18px] font-medium">Pause access for {pausing?.display_name}?</h2>
          <p className="mt-2 text-[14px] leading-[22px] text-ink-2">
            They are signed out at once and cannot sign in until you restore access. Their documents, chats and audit history stay as they are, and this action is written to the audit log.
          </p>
          <div className="mt-4">
            <Field label="Reason (optional)" htmlFor="pause-reason" hint="Recorded in the audit log, up to 200 characters.">
              <Input id="pause-reason" value={reason} maxLength={200} onChange={(event) => setReason(event.target.value)} />
            </Field>
          </div>
          <div className="mt-6 flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setPausing(null)} disabled={pauseBusy}>Cancel</Button>
            <Button variant="danger" loading={pauseBusy} onClick={() => void confirmPause()}>Pause access</Button>
          </div>
        </div>
      </Modal>
    </Page>
  );
}

type Option = { code: string; name: string };
type Dept = { id: number; name: string };

function useMini(onSubmit: (json: Record<string, unknown>) => Promise<void>) {
  const [busy, setBusy] = useState(false);
  return {
    busy,
    run: async (event: FormEvent, json: Record<string, unknown>) => {
      event.preventDefault();
      setBusy(true);
      await onSubmit(json);
      setBusy(false);
    },
  };
}

function InviteForm({ roles, departments, domain, onSubmit }: { roles: Option[]; departments: Dept[]; domain: string; onSubmit: (json: Record<string, unknown>) => Promise<void> }) {
  const id = useId();
  const [username, setUsername] = useState("");
  const [role, setRole] = useState(roles.find((r) => r.code === "member")?.code ?? roles[0]?.code ?? "");
  const [department, setDepartment] = useState("");
  const { busy, run } = useMini(onSubmit);
  return (
    <form className="grid gap-4 sm:grid-cols-3" onSubmit={(e) => run(e, { username, role, department_id: department ? Number(department) : null })}>
      <Field htmlFor={`${id}-e`} label="Username" hint="Letters, numbers, dots, dashes"><SuffixInput id={`${id}-e`} suffix={`@${domain}`} required maxLength={30} value={username} onChange={(e) => setUsername(e.target.value.toLowerCase().replace(/[^a-z0-9._-]/g, ""))} /></Field>
      <Field htmlFor={`${id}-r`} label="Role"><Select id={`${id}-r`} value={role} onChange={(e) => setRole(e.target.value)}>{roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</Select></Field>
      <Field htmlFor={`${id}-d`} label="Department"><Select id={`${id}-d`} value={department} onChange={(e) => setDepartment(e.target.value)}><option value="">None</option>{departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select></Field>
      <div className="sm:col-span-3"><Button type="submit" loading={busy}>Create invitation</Button></div>
    </form>
  );
}

function CreateForm({ roles, departments, domain, onSubmit }: { roles: Option[]; departments: Dept[]; domain: string; onSubmit: (json: Record<string, unknown>) => Promise<void> }) {
  const id = useId();
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [role, setRole] = useState(roles.find((r) => r.code === "member")?.code ?? roles[0]?.code ?? "");
  const [department, setDepartment] = useState("");
  const { busy, run } = useMini(onSubmit);
  return (
    <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => run(e, { display_name: name, username, role, department_id: department ? Number(department) : null })}>
      <Field htmlFor={`${id}-n`} label="Name"><Input id={`${id}-n`} required value={name} onChange={(e) => setName(e.target.value)} /></Field>
      <Field htmlFor={`${id}-e`} label="Username" hint="Letters, numbers, dots, dashes"><SuffixInput id={`${id}-e`} suffix={`@${domain}`} required maxLength={30} value={username} onChange={(e) => setUsername(e.target.value.toLowerCase().replace(/[^a-z0-9._-]/g, ""))} /></Field>
      <Field htmlFor={`${id}-r`} label="Role"><Select id={`${id}-r`} value={role} onChange={(e) => setRole(e.target.value)}>{roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</Select></Field>
      <Field htmlFor={`${id}-d`} label="Department"><Select id={`${id}-d`} value={department} onChange={(e) => setDepartment(e.target.value)}><option value="">None</option>{departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select></Field>
      <div className="sm:col-span-2"><Button type="submit" loading={busy}>Create account</Button></div>
    </form>
  );
}
