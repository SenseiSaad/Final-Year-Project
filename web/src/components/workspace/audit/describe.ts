import type { AuditEventItem } from "@/lib/workspace-api";

/* Event types as plain text. Anything unknown falls back to the raw type. */
const labels: Record<string, string> = {
  "chat.question": "Asked a question",
  "chat.thread.create": "Started a chat",
  "chat.thread.delete": "Deleted a chat",
  "document.search": "Searched documents",
  "document.upload": "Uploaded a document",
  "document.access.update": "Changed document access",
  "document.delete": "Deleted a document",
  "document.view": "Opened a document",
  "document.download": "Downloaded a document",
  "team.message.create": "Posted in a room",
  "team.room.create": "Created a room",
  "team.room.update": "Changed a room",
  "team.room.delete": "Deleted a room",
  "department.create": "Created a department",
  "department.update": "Changed a department",
  "department.delete": "Deleted a department",
  "member.create": "Added a person",
  "member.update": "Changed a person",
  "role.create": "Created a role",
  "role.update": "Changed a role",
  "role.delete": "Deleted a role",
  "announcement.create": "Posted an announcement",
  "announcement.update": "Changed an announcement",
  "announcement.delete": "Deleted an announcement",
  "audit.verify": "Verified the audit chain",
  "audit.history.view": "Opened a person's timeline",
  "audit.export": "Exported the audit log",
  "auth.signup": "Created the workspace",
  "auth.login": "Signed in",
  "auth.login.fail": "Failed sign-in",
  "auth.password.change": "Changed their password",
  "auth.password.reset": "Reset their password",
  "invite.create": "Invited someone",
  "invite.accept": "Accepted an invitation",
  "invite.revoke": "Cancelled an invitation",
  "member.deactivate": "Paused someone's access",
  "member.reactivate": "Restored someone's access",
  "member.freeze": "Account frozen after strikes",
  "moderation.flag": "Message blocked by moderation",
  "share.create": "Shared a document outside the workspace",
  "share.revoke": "Stopped sharing a document",
  "share.download": "Downloaded a shared document",
  "document.reindex": "Re-indexed a document",
  "document.version": "Uploaded a new version",
  "chat.rate": "Rated an answer",
  "attendance.check_in": "Checked in",
  "attendance.check_out": "Checked out",
  "attendance.strike": "Received an attendance strike",
  "meeting.auto_create": "Meeting scheduled by the assistant",
  "meeting.create": "Scheduled a meeting",
  "meeting.cancel": "Cancelled a meeting",
  "form.generate": "Drafted a form",
  "form.template_create": "Saved a company template",
  "form.template_update": "Changed a company template",
  "form.template_delete": "Removed a company template",
  "form.letterhead_update": "Changed the letterhead",
  "form.draft": "Drafted a letter",
  "ai.settings.update": "Changed AI settings",
  "team.message.edit": "Edited a message",
  "note.create": "Saved a note",
  "ai.cloud_send": "Sent typed text to a cloud model",
  "workspace.create": "Set up the workspace",
  "abuse.rate_limited": "Was slowed down for acting too quickly",
  "abuse.repeat": "Sent the same message repeatedly",
  "abuse.muted": "Was paused from AI and rooms",
  "abuse.injection_attempt": "Tried to override the assistant's instructions",
  "abuse.injection_in_document": "Uploaded a file with instructions aimed at the assistant",
  "ai.cloud_blocked": "Refused to send documents to a cloud model",
  "workspace.update": "Changed workspace details",
  "account.update": "Updated their profile",
  "account.export": "Exported their data",
};

export function eventLabel(type: string): string {
  return labels[type] ?? type;
}

const taskNames: Record<string, string> = { doc_qa: "document question", form_draft: "form or letter" };

function text(value: unknown): string {
  return typeof value === "string" ? value : typeof value === "number" ? String(value) : "";
}

/* The one line shown beside the label in the ledger */
export function eventSummary(event: AuditEventItem): string {
  const d = event.details;
  switch (event.event_type) {
    case "chat.question":
      return text(d.question);
    case "document.search":
      return d.query ? `“${text(d.query)}”` : "";
    case "document.access.update":
      return [text(d.title), d.previous_access && d.access ? `${text(d.previous_access)} to ${text(d.access)}` : ""].filter(Boolean).join(", ");
    case "team.message.create":
      return text(d.room);
    case "audit.verify":
      return d.valid ? "Chain intact" : "Chain broken";
    case "audit.history.view":
      return text(d.viewed);
    case "team.message.edit":
      return [text(d.room), d.by_other ? `edited ${text(d.author)}'s message` : ""].filter(Boolean).join(" · ");
    case "ai.cloud_send":
      return [text(d.provider), taskNames[text(d.task)] ?? text(d.task), d.characters ? `${text(d.characters)} characters` : ""].filter(Boolean).join(" · ");
    case "ai.cloud_blocked":
      return [text(d.provider), taskNames[text(d.task)] ?? text(d.task)].filter(Boolean).join(" · ");
    default:
      return text(d.title) || text(d.name) || text(d.username) || text(d.code) || text(d.room) || text(d.email);
  }
}

export function keyLabel(key: string): string {
  const spaced = key.replace(/[._]/g, " ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

/* Details values as readable text: lists joined, flags as Yes and No, objects as JSON */
export function valueText(value: unknown): string {
  if (value === null || value === undefined || value === "") return "None";
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) {
    if (value.length === 0) return "None";
    return value
      .map((item) => {
        if (typeof item === "string" || typeof item === "number") return String(item);
        if (item && typeof item === "object" && typeof (item as { title?: unknown }).title === "string") return (item as { title: string }).title;
        return JSON.stringify(item);
      })
      .join(", ");
  }
  return JSON.stringify(value);
}
