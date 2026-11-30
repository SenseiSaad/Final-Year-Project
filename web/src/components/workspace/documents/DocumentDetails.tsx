"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { Download, Pencil, RefreshCw, Trash2, Upload, X } from "lucide-react";
import { useCallback, useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Tag, ErrorNote } from "@/components/workspace/ui";
import { Segmented } from "@/components/ui/Segmented";
import { useResource } from "@/hooks/useResource";
import { downloadFromApi, errorMessage, formatBytes, formatDateTime, postForm, type Bootstrap } from "@/lib/workspace-api";

import { useWorkspace } from "../WorkspaceContext";
import { AccessFields, type AccessValue } from "./AccessFields";
import { accessModeLabel, type LibraryDocument } from "./support";

gsap.registerPlugin(useGSAP);

type Request = <T>(path: string, options?: { method?: "GET" | "POST" | "PATCH" | "DELETE"; json?: unknown }) => Promise<T>;

function seed(doc: LibraryDocument): AccessValue {
  return {
    mode: doc.access_mode,
    departmentId: doc.department ? String(doc.department.id) : "",
    roles: doc.grants?.roles ?? [],
    departments: doc.grants?.departments ?? [],
    personas: doc.grants?.personas ?? [],
  };
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[104px_minmax(0,1fr)] gap-3 py-2.5 text-[14px]">
      <dt className="text-ink-3">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </div>
  );
}

/*
  Details of one document: its access settings, passages, hash, download and
  delete. Editing swaps the read-only view for the same fields used on upload.
  The parent keys this by document id, so state resets when another is chosen.
*/
export function DocumentDetails({
  doc,
  boot,
  request,
  animate,
  onClose,
  onSaved,
  onReindexed,
  onDownload,
  onDelete,
}: {
  doc: LibraryDocument;
  boot: Bootstrap;
  request: Request;
  /** Slide in on mount (the inline panel); the sheet is animated by its dialog instead */
  animate: boolean;
  onClose: () => void;
  onSaved: (doc: LibraryDocument) => void;
  onReindexed: (doc: LibraryDocument) => void;
  onDownload: (doc: LibraryDocument) => Promise<void>;
  onDelete: (doc: LibraryDocument) => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState<AccessValue>(() => seed(doc));
  const [title, setTitle] = useState(doc.title);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reindexing, setReindexing] = useState(false);

  useGSAP(
    () => {
      if (!animate) return;
      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.from(root.current, { x: 16, opacity: 0, duration: 0.4, ease: "power3.out", clearProps: "transform,opacity" });
      });
      return () => mm.revert();
    },
    { scope: root },
  );

  async function download() {
    setError(null);
    try {
      await onDownload(doc);
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  async function reindex() {
    setReindexing(true);
    setError(null);
    try {
      const result = await request<{ document: LibraryDocument }>(`/documents/${doc.id}/reindex/`, { method: "POST", json: {} });
      onReindexed(result.document);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setReindexing(false);
    }
  }

  async function save() {
    setBusy(true);
    setError(null);
    const json: Record<string, unknown> = { title: title.trim(), access_mode: value.mode };
    if (boot.capabilities.upload_scope) {
      json.department_id = value.mode === "rbac" && value.departmentId ? Number(value.departmentId) : value.mode === "rbac" ? null : (doc.department?.id ?? null);
      json.grants = value.mode === "scope" ? { roles: value.roles, departments: value.departments, personas: value.personas } : { roles: [], departments: [], personas: [] };
    }
    try {
      const result = await request<{ document: LibraryDocument }>(`/documents/${doc.id}/`, { method: "PATCH", json });
      setEditing(false);
      onSaved(result.document);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div ref={root} className="grid gap-5">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="break-words text-[16px] font-medium leading-[24px]">{doc.title}</h2>
          <p className="break-all font-mono text-[12px] leading-[20px] text-ink-3">{doc.filename}</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close details"
          className="grid size-8 shrink-0 place-items-center rounded-[8px] text-ink-3 transition-colors duration-150 hover:bg-hover hover:text-ink"
        >
          <X className="size-4" strokeWidth={1.5} />
        </button>
      </div>

      {editing ? (
        <form
          className="grid gap-5"
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          <Field htmlFor="edit-title" label="Title">
            <Input id="edit-title" value={title} onChange={(event) => setTitle(event.target.value)} maxLength={200} required />
          </Field>
          <AccessFields boot={boot} value={value} onChange={setValue} idPrefix="edit" />
          <p className="text-[13px] text-ink-3">Changes apply immediately and are recorded in the audit log.</p>
          {error && <ErrorNote message={error} />}
          <div className="flex justify-end gap-2">
            <Button
              variant="ghost"
              onClick={() => {
                setEditing(false);
                setError(null);
                setTitle(doc.title);
                setValue(seed(doc));
              }}
            >
              Cancel
            </Button>
            <Button type="submit" loading={busy} disabled={!title.trim()}>
              Save access
            </Button>
          </div>
        </form>
      ) : (
        <>
          <dl className="divide-y divide-line border-y border-line">
            <Row label="Access">
              <span className="flex flex-wrap items-center gap-2">
                <Tag>{accessModeLabel(doc.access_mode)}</Tag>
              </span>
              <span className="mt-1.5 block text-ink-2">{doc.access_summary}</span>
            </Row>
            <Row label="Department">{doc.department?.name ?? "Company-wide"}</Row>
            <Row label="Owner">{doc.owner}</Row>
            <Row label="Added">
              <span className="tabular-nums">{formatDateTime(doc.created_at)}</span>
            </Row>
            <Row label="Size">
              <span className="tabular-nums">{formatBytes(doc.size_bytes)}</span>
            </Row>
            <Row label="Passages">
              <span className="tabular-nums">
                {doc.chunk_count} {doc.chunk_count === 1 ? "passage" : "passages"} indexed
              </span>
              {doc.indexed_at && <span className="mt-1 block text-[13px] text-ink-3 tabular-nums">Last indexed {formatDateTime(doc.indexed_at)}</span>}
              {doc.index_note && <span className="mt-1 block text-[13px] text-danger">{doc.index_note} Re-index to update it.</span>}
            </Row>
            {doc.sha256 && (
              <Row label="SHA-256">
                <span className="break-all font-mono text-[12px] leading-[20px] text-ink-2">{doc.sha256}</span>
              </Row>
            )}
          </dl>
          <Versions doc={doc} onReplaced={onReindexed} />
          {doc.can_edit && <Sharing doc={doc} />}
          {error && <ErrorNote message={error} />}
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => void download()}>
              <Download className="size-4" strokeWidth={1.5} />
              Download
            </Button>
            {doc.can_edit && (
              <Button variant="secondary" onClick={() => setEditing(true)}>
                <Pencil className="size-4" strokeWidth={1.5} />
                Edit access
              </Button>
            )}
            {doc.can_edit && (
              <Button variant="secondary" loading={reindexing} onClick={() => void reindex()}>
                <RefreshCw className="size-4" strokeWidth={1.5} />
                Re-index
              </Button>
            )}
            {doc.can_delete && (
              <Button variant="danger" onClick={() => onDelete(doc)}>
                <Trash2 className="size-4" strokeWidth={1.5} />
                Delete
              </Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

type VersionRow = { number: number; filename: string; size_bytes: number; uploaded_at: string; by: string; note: string; current: boolean };

/* Every file this document has had. The owner or an administrator can upload a newer one; the old one stays here. */
function Versions({ doc, onReplaced }: { doc: LibraryDocument; onReplaced: (doc: LibraryDocument) => void }) {
  const { request } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<{ versions: VersionRow[] }>(`/documents/${doc.id}/versions/?v=${doc.version ?? 1}`, { signal }), [request, doc.id, doc.version]);
  const { data, error, reload } = useResource(load);
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  async function upload(file: File) {
    setBusy(true);
    setFailure(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const result = await postForm<{ document: LibraryDocument }>(`/documents/${doc.id}/versions/`, form);
      onReplaced(result.document);
      reload();
    } catch (e) {
      setFailure(errorMessage(e));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-[14px] font-medium">Versions</h3>
        {doc.can_edit && (
          <>
            <input ref={input} type="file" hidden onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
            <Button variant="secondary" size="sm" loading={busy} onClick={() => input.current?.click()}>
              <Upload className="size-4" strokeWidth={1.5} />
              Upload new version
            </Button>
          </>
        )}
      </div>
      {error && <div className="mt-2"><ErrorNote message={error} /></div>}
      {failure && <div className="mt-2"><ErrorNote message={failure} /></div>}
      <ul className="mt-2 divide-y divide-line">
        {(data?.versions ?? []).map((v) => (
          <li key={v.number} className="flex items-center justify-between gap-3 py-2 text-[13px]">
            <span className="min-w-0">
              <span className="block truncate text-ink">
                Version {v.number}
                {v.current ? " (current)" : ""} · <span className="font-mono text-[12px]">{v.filename}</span>
              </span>
              <span className="block text-ink-3 tabular-nums">
                {formatDateTime(v.uploaded_at)} · {formatBytes(v.size_bytes)}
                {v.note ? ` · ${v.note}` : ""}
              </span>
            </span>
            <button
              type="button"
              aria-label={`Download version ${v.number}`}
              onClick={() => void downloadFromApi(`/documents/${doc.id}/versions/${v.number}/file/`, v.filename, "").catch((e) => setFailure(errorMessage(e)))}
              className="grid size-8 shrink-0 place-items-center rounded-[8px] text-ink-3 transition-colors hover:bg-hover hover:text-ink"
            >
              <Download className="size-4" strokeWidth={1.5} />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

type ShareRow = { id: number; recipient: string; company: string; company_code?: string | null; expires_at: string | null };

/* Read-only sharing with another company by its unique code (or with one person there by email). The owner picks an
   optional end date and can stop at any time. */
function Sharing({ doc }: { doc: LibraryDocument }) {
  const { request } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<{ shares: ShareRow[] }>(`/documents/${doc.id}/shares/`, { signal }), [request, doc.id]);
  const { data, error, reload } = useResource(load);
  const [mode, setMode] = useState(0); // 0: company code, 1: email only
  const [code, setCode] = useState("");
  const [email, setEmail] = useState("");
  const [until, setUntil] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  async function add(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFailure(null);
    try {
      await request(`/documents/${doc.id}/shares/`, { method: "POST", json: { ...(mode === 0 ? { company_code: code.trim() } : {}), email: email.trim() || undefined, expires_at: until || undefined } });
      setCode("");
      setEmail("");
      setUntil("");
      reload();
    } catch (e) {
      setFailure(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function stop(id: number) {
    try {
      await request(`/documents/${doc.id}/shares/${id}/`, { method: "DELETE" });
      reload();
    } catch (e) {
      setFailure(errorMessage(e));
    }
  }

  return (
    <div>
      <h3 className="text-[14px] font-medium">Share with another company</h3>
      <p className="mt-1 text-[13px] leading-[20px] text-ink-3">
        Enter the other company&apos;s unique code (they find it under Account). Their Owner receives the file, or name one person there. They read and download it and can ask the chat about it, but cannot change it.
      </p>
      {error && <div className="mt-2"><ErrorNote message={error} /></div>}
      <ul className="mt-2 divide-y divide-line">
        {(data?.shares ?? []).map((s) => (
          <li key={s.id} className="flex items-center justify-between gap-3 py-2 text-[13px]">
            <span className="min-w-0 truncate">
              {s.recipient} at {s.company}
              {s.company_code ? ` (${s.company_code})` : ""}
              {s.expires_at ? ` · until ${formatDateTime(s.expires_at)}` : ""}
            </span>
            <Button variant="ghost" size="sm" onClick={() => void stop(s.id)}>
              Stop sharing
            </Button>
          </li>
        ))}
      </ul>
      <Segmented label="Share using" options={["Company code", "Email only"]} value={mode} onChange={setMode} className="mt-3" />
      <form onSubmit={add} className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_9.5rem_auto]">
        {mode === 0 && <Input aria-label="Company code" placeholder="DT-ABC123" required autoCapitalize="characters" autoComplete="off" className="font-mono uppercase" value={code} onChange={(e) => setCode(e.target.value)} />}
        <Input
          aria-label={mode === 0 ? "Email of one person there (optional)" : "Email of the person"}
          type="email"
          placeholder={mode === 0 ? "Person's email (optional)" : "name@company.com"}
          required={mode === 1}
          className={mode === 1 ? "sm:col-span-2" : undefined}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Input aria-label="Stop sharing on (optional)" type="date" value={until} onChange={(e) => setUntil(e.target.value)} />
        <Button type="submit" loading={busy}>
          Share
        </Button>
      </form>
      {failure && <div className="mt-2"><ErrorNote message={failure} /></div>}
    </div>
  );
}
