/*
  Browser client for the Django workspace API. The base URL is public by design
  (NEXT_PUBLIC_*); provider keys live only on the Django server.
  Sign-in lives in HttpOnly cookies set by Django, so the browser sends them with every request
  (credentials: "include") and no script can read them. A custom X-Requested-With header goes on
  every call: cross-site pages cannot add it, which stops forged requests.
  The `persona` argument is kept only so existing call sites compile; it is ignored.
*/

export const DEMO_PERSONA = "";
const GUARD = { "X-Requested-With": "docutrust" };

/* In development the API lives on the same machine as the page. Browsers treat localhost and 127.0.0.1 as different
   sites and will not send the sign-in cookie between them, so the API address uses whichever name the page was opened with. */
function developmentApi() {
  const host = typeof window !== "undefined" && window.location.hostname === "localhost" ? "localhost" : "127.0.0.1";
  return `http://${host}:8300`;
}

export const API_BASE = (process.env.NEXT_PUBLIC_WORKSPACE_API_URL ?? (process.env.NODE_ENV === "development" ? developmentApi() : "")).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  data: Record<string, unknown>;
  constructor(message: string, status: number, data: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export type RequestOptions = {
  persona?: string;
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  json?: unknown;
  signal?: AbortSignal;
};

async function readError(response: Response): Promise<ApiError> {
  let data: Record<string, unknown> = {};
  try {
    data = await response.json();
  } catch {
    /* non-JSON error body */
  }
  const message = typeof data.error === "string" ? data.error : `The server answered ${response.status}.`;
  return new ApiError(message, response.status, data);
}

let refreshing: Promise<boolean> | null = null;

/* One refresh at a time: the short access cookie expired, the longer refresh cookie may still be good */
function refreshSession(): Promise<boolean> {
  refreshing ??= fetch(`${API_BASE}/api/workspace/auth/refresh/`, { method: "POST", credentials: "include", headers: GUARD })
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export async function apiRequest<T>(path: string, options: RequestOptions): Promise<T> {
  try {
    return await send<T>(path, options);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401 && !path.startsWith("/auth/") && (await refreshSession())) {
      return send<T>(path, options);
    }
    throw error;
  }
}

async function send<T>(path: string, { method = "GET", json, signal }: RequestOptions): Promise<T> {
  if (!API_BASE) {
    throw new ApiError("The workspace backend is not configured for this deployment (NEXT_PUBLIC_WORKSPACE_API_URL).", 0);
  }
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/workspace${path}`, {
      method,
      signal,
      cache: "no-store",
      credentials: "include",
      headers: {
        ...GUARD,
        ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: json !== undefined ? JSON.stringify(json) : undefined,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Could not reach the workspace backend. Check that the Django server is running.", 0);
  }
  if (!response.ok) throw await readError(response);
  return (await response.json()) as T;
}

export type StreamEvent =
  | { event: "start"; data: { sources: { title: string }[] } }
  | { event: "token"; data: { t: string } }
  | { event: "done"; data: { thread: ChatThread; messages: ChatMessage[] } }
  | { event: "error"; data: { error: string; status?: number } };

/* Asks a question and reports the answer as it is written. Resolves when the stream ends; throws ApiError when it could not start. */
export async function streamChat(threadId: number, json: unknown, onEvent: (event: StreamEvent) => void, signal?: AbortSignal): Promise<void> {
  if (!API_BASE) throw new ApiError("The workspace backend is not configured for this deployment (NEXT_PUBLIC_WORKSPACE_API_URL).", 0);
  const open = () =>
    fetch(`${API_BASE}/api/workspace/chats/${threadId}/messages/stream/`, {
      method: "POST",
      signal,
      cache: "no-store",
      credentials: "include",
      headers: { ...GUARD, "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(json),
    });
  let response: Response;
  try {
    response = await open();
    if (response.status === 401 && (await refreshSession())) response = await open();
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Could not reach the workspace backend. Check that the Django server is running.", 0);
  }
  if (!response.ok || !response.body) throw await readError(response);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let end: number;
    while ((end = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      const name = /^event: (.+)$/m.exec(block)?.[1];
      const data = /^data: (.+)$/m.exec(block)?.[1];
      if (name && data) onEvent({ event: name, data: JSON.parse(data) } as StreamEvent);
    }
  }
}

/* XMLHttpRequest gives real upload progress, which fetch cannot. */
export function uploadRequest<T>(
  path: string,
  persona: string,
  form: FormData,
  onProgress: (fraction: number) => void,
  onUploaded: () => void,
): Promise<T> {
  return new Promise((resolve, reject) => {
    if (!API_BASE) {
      reject(new ApiError("The workspace backend is not configured for this deployment.", 0));
      return;
    }
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/api/workspace${path}`);
    xhr.withCredentials = true;
    xhr.setRequestHeader("X-Requested-With", "docutrust");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.upload.onload = onUploaded;
    xhr.onerror = () => reject(new ApiError("Could not reach the workspace backend.", 0));
    xhr.onload = () => {
      let data: Record<string, unknown> = {};
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        /* non-JSON body */
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as T);
      else reject(new ApiError(typeof data.error === "string" ? data.error : `Upload failed (${xhr.status}).`, xhr.status, data));
    };
    xhr.send(form);
  });
}

/* Sends a form (a file and a note) and returns the JSON answer; used where upload progress is not needed */
export async function postForm<T>(path: string, form: FormData): Promise<T> {
  if (!API_BASE) throw new ApiError("The workspace backend is not configured.", 0);
  const send = () => fetch(`${API_BASE}/api/workspace${path}`, { method: "POST", credentials: "include", headers: GUARD, body: form });
  let response = await send();
  if (response.status === 401 && (await refreshSession())) response = await send();
  if (!response.ok) throw await readError(response);
  return (await response.json()) as T;
}

/* Saves the audit rows matching `query` (type, from, to, q) as a CSV file */
export async function downloadAuditCsv(query: string) {
  if (!API_BASE) throw new ApiError("The workspace backend is not configured.", 0);
  const url = `${API_BASE}/api/workspace/audit/export/${query ? `?${query}` : ""}`;
  let response = await fetch(url, { credentials: "include", headers: GUARD });
  if (response.status === 401 && (await refreshSession())) response = await fetch(url, { credentials: "include", headers: GUARD });
  if (!response.ok) throw await readError(response);
  const href = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = href;
  link.download = `audit-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(href);
}

// eslint-disable-next-line @typescript-eslint/no-unused-vars
export async function downloadDocument(id: number, filename: string, _persona?: string) {
  if (!API_BASE) throw new ApiError("The workspace backend is not configured.", 0);
  const response = await fetch(`${API_BASE}/api/workspace/documents/${id}/file/`, { credentials: "include", headers: GUARD });
  if (!response.ok) throw await readError(response);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/* ---------------------------------------------------------------- types */

export type Department = { id: number; name: string; parent_id: number | null; description: string };
export type Role = {
  id: number;
  code: string;
  name: string;
  description: string;
  permissions: string[];
  is_system: boolean;
  rank: number;
};
export type Member = {
  id: number;
  username: string;
  display_name: string;
  role: { id: number; code: string; name: string };
  department: Department | null;
  reports_to_id: number | null;
  managed_department_ids: number[];
  is_active: boolean;
  status: "active" | "deactivated" | "frozen";
  email: string;
  is_protected: boolean;
};
export type Capabilities = {
  upload_scope: boolean;
  create_rooms: boolean;
  manage_departments: boolean;
  manage_members: boolean;
  invite_members: boolean;
  manage_roles: boolean;
  view_audit: boolean;
  view_usage: boolean;
  manage_workspace: boolean;
  manage_ai: boolean;
  manage_announcements: boolean;
};
export type ProviderInfo = {
  id: "auto" | "local" | "gemini" | "hosted";
  label: string;
  kind: "auto" | "local" | "cloud";
  external: boolean;
  status: string;
  available: boolean;
  note: string;
  models: string[];
  default_model: string;
};
export type ModelCatalog = { providers: ProviderInfo[]; selected: { provider: string; model: string }; mode?: "private" | "cloud" };
export type Bootstrap = {
  user: {
    id: number;
    username: string;
    display_name: string;
    role: { code: string; name: string; permissions: string[] };
    department: Department | null;
  };
  capabilities: Capabilities;
  personas: Member[];
  departments: Department[];
  roles: Role[];
  permission_catalog: { key: string; label: string; description: string }[];
  models: ModelCatalog;
  limits: { max_upload_bytes: number; extensions: string[] };
  workspace: { id: number; name: string; code: string | null };
};
export type DocumentItem = {
  id: number;
  title: string;
  filename: string;
  size_bytes: number;
  owner: string;
  department: Department | null;
  access_mode: "rbac" | "scope";
  access_summary: string;
  chunk_count: number;
  created_at: string;
  can_edit: boolean;
  can_delete: boolean;
  grants?: { roles: number[]; departments: number[]; personas: number[] };
};
export type Note = { id: number; title: string; body: string; pinned: boolean; created_at: string; updated_at: string };
export type Announcement = {
  id: number;
  title: string;
  body: string;
  level: "info" | "important";
  pinned: boolean;
  author: string;
  created_at: string;
};
export type SearchHit = { document_id: number; title: string; page: number | null; snippet: string };
export type Citation = { source: number; document_id: number; title: string; page: number | null; snippet: string };
export type ChatThread = { id: number; title: string; provider: string; model: string; updated_at: string };
export type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  status: "" | "answered" | "refused";
  citations: Citation[];
  /** Set when the reply is a drafted form, letter or email: the template name */
  draft_title: string;
  provider: string;
  model: string;
  response_ms?: number | null;
  rating: number | null;
  created_at: string;
};
export type Room = {
  id: number;
  name: string;
  description: string;
  scope: "workspace" | "department" | "members";
  department: Department | null;
  is_general: boolean;
  meeting_assistant: boolean;
  member_ids: number[];
  created_by: string;
  can_manage: boolean;
};
export type RoleRef = { code: string; name: string; rank?: number };
export type RoomMessage = {
  id: number;
  sender: string;
  sender_id: number | null;
  role: RoleRef | null;
  content: string;
  created_at: string;
  edited_at: string | null;
  edited_by: string | null;
  can_edit: boolean;
};
export type AuditEventItem = {
  sequence: number;
  timestamp: string;
  actor_id: number | null;
  actor: string;
  role: string;
  department: string;
  event_type: string;
  object_type: string;
  object_id: string;
  details: Record<string, unknown>;
  previous_hash: string;
  event_hash: string;
};
export type AuditPerson = Member & {
  events: number;
  last_active: string | null;
  searches: number;
  uploads: number;
  shares: number;
};

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  const mb = bytes / (1024 * 1024);
  return `${Number.isInteger(mb) ? mb : mb.toFixed(1)} MB`;
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

const DAY = 86_400_000;

/* "Today 14:05", "Yesterday 09:30", "12 Nov" */
export function formatWhen(iso: string): string {
  const date = new Date(iso);
  const days = Math.floor((startOfDay(new Date()) - startOfDay(date)) / DAY);
  const time = date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  if (days === 0) return `Today ${time}`;
  if (days === 1) return `Yesterday ${time}`;
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(days > 300 ? { year: "numeric" } : {}) });
}

function startOfDay(date: Date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join("");
}


/* ------------------------------------------------ forms, attendance, account */

export type FormField = { key: string; label: string; required: boolean; hint: string };
export type FormTemplate = { id: string; name: string; kind: "application" | "letter" | "email" | "form"; fields: FormField[] };
export type FormDraft = { title: string; text: string; ai: boolean };

export type AttendanceRecord = { id: number; member_id: number; day: string; check_in: string; check_out: string | null; note: string };
export type AttendancePerson = { id: number; display_name: string; role: string; today: AttendanceRecord | null };
export type AttendanceView = {
  today: string;
  month: string;
  member_id: number;
  mine_today: AttendanceRecord | null;
  records: AttendanceRecord[];
  people: AttendancePerson[];
  summary: { absent_days: string[]; strikes: number; strikes_to_freeze: number; absences_per_strike: number; status: string };
  can_evaluate: boolean;
};

export type Account = {
  username: string;
  display_name: string;
  role: string;
  department: string;
  email: string;
  phone: string;
  designation: string;
  employee_id: string;
  address: string;
  reports_to: string;
  joined: string;
};

/** Fetches a file from the workspace API and saves it in the browser */
export async function downloadFromApi(path: string, filename: string, persona: string, json?: unknown) {
  if (!API_BASE) throw new ApiError("The workspace backend is not configured.", 0);
  const response = await fetch(`${API_BASE}/api/workspace${path}`, {
    method: json === undefined ? "GET" : "POST",
    credentials: "include",
    headers: { ...GUARD, ...(json === undefined ? {} : { "Content-Type": "application/json" }) },
    body: json === undefined ? undefined : JSON.stringify(json),
  });
  if (!response.ok) throw await readError(response);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export type Invite = {
  id: number;
  email: string;
  role: { code: string; name: string };
  department: { id: number; name: string } | null;
  state: "pending" | "used" | "revoked" | "expired";
  expires_at: string;
  created_at: string;
  created_by: string;
};
