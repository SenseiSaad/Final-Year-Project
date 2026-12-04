"use client";

import { Pencil, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Field";
import { cn } from "@/lib/cn";
import { formatTime, type Member, type RoleRef, type RoomMessage } from "@/lib/workspace-api";

import { RoleBadge } from "../RoleBadge";
import { Avatar } from "../ui";
import { MessageText } from "./mentions";

const GAP = 10 * 60_000;

type Run = { key: number; sender: string; role: RoleRef | null; own: boolean; time: string; messages: RoomMessage[] };
type Day = { key: string; label: string; runs: Run[] };

function dayKey(date: Date) {
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

function dayLabel(date: Date) {
  const today = new Date();
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1);
  if (dayKey(date) === dayKey(today)) return "Today";
  if (dayKey(date) === dayKey(yesterday)) return "Yesterday";
  return date.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", ...(date.getFullYear() !== today.getFullYear() ? { year: "numeric" } : {}) });
}

/* Messages grouped by day, then by consecutive sender */
export function groupMessages(messages: RoomMessage[], userId: number | undefined): Day[] {
  const days: Day[] = [];
  let previous: RoomMessage | null = null;
  for (const message of messages) {
    const date = new Date(message.created_at);
    const key = dayKey(date);
    let day = days[days.length - 1];
    if (!day || day.key !== key) {
      day = { key, label: dayLabel(date), runs: [] };
      days.push(day);
      previous = null;
    }
    const run = day.runs[day.runs.length - 1];
    const sameRun =
      run && previous && previous.sender_id === message.sender_id && previous.sender === message.sender && date.getTime() - new Date(previous.created_at).getTime() < GAP;
    if (sameRun) run.messages.push(message);
    else
      day.runs.push({
        key: message.id,
        sender: message.sender,
        role: message.role,
        own: userId !== undefined && message.sender_id === userId,
        time: message.created_at,
        messages: [message],
      });
    previous = message;
  }
  return days;
}

export function RoomMessages({
  days,
  fresh,
  people,
  onEdit,
  onDelete,
}: {
  days: Day[];
  fresh: ReadonlySet<number>;
  people: Member[];
  onEdit: (id: number, content: string) => Promise<string | null>;
  onDelete: (id: number) => Promise<string | null>;
}) {
  const [editing, setEditing] = useState<number | null>(null);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  function begin(message: RoomMessage) {
    setEditing(message.id);
    setDraft(message.content);
    setProblem(null);
  }

  async function remove(message: RoomMessage, who: string) {
    if (!window.confirm(who === "You" ? "Delete your message?" : `Delete ${who}'s message? This cannot be undone.`)) return;
    const failure = await onDelete(message.id);
    if (failure) window.alert(failure);
  }

  async function save(message: RoomMessage) {
    const text = draft.trim();
    if (!text) return;
    if (text === message.content) {
      setEditing(null);
      return;
    }
    setSaving(true);
    const failure = await onEdit(message.id, text);
    setSaving(false);
    if (failure) setProblem(failure);
    else setEditing(null);
  }

  return (
    <ol className="mx-auto w-full max-w-[60rem] px-5 pb-4 sm:px-8">
      {days.map((day) => (
        <li key={day.key}>
          <div className="flex items-center gap-4 py-5" role="separator" aria-label={day.label}>
            <span aria-hidden="true" className="h-px flex-1 bg-line" />
            <span aria-hidden="true" className="text-[13px] text-ink-3">
              {day.label}
            </span>
            <span aria-hidden="true" className="h-px flex-1 bg-line" />
          </div>
          <ol className="grid grid-cols-1 gap-4">
            {day.runs.map((run) => (
              <li key={run.key} className={cn("flex gap-3", run.own && "justify-end")}>
                {!run.own && <Avatar name={run.sender} className="mt-0.5" />}
                <div className={cn("min-w-0", run.own ? "max-w-[min(34rem,88%)]" : "flex-1")}>
                  <p className={cn("flex items-baseline gap-2", run.own && "justify-end")}>
                    <span className="truncate text-[14px] font-medium">{run.own ? "You" : run.sender}</span>
                    <RoleBadge role={run.role} className="self-center" />
                    <time dateTime={run.time} className="shrink-0 font-mono text-[12px] text-ink-3">
                      {formatTime(run.time)}
                    </time>
                  </p>
                  <div className={cn("mt-1 grid gap-1", run.own && "justify-items-end")}>
                    {run.messages.map((message) =>
                      editing === message.id ? (
                        <form
                          key={message.id}
                          className="grid w-full gap-2"
                          onSubmit={(event) => {
                            event.preventDefault();
                            void save(message);
                          }}
                        >
                          <Textarea
                            aria-label="Edit message"
                            autoFocus
                            rows={2}
                            maxLength={4000}
                            value={draft}
                            onChange={(event) => setDraft(event.target.value)}
                            onKeyDown={(event) => {
                              if (event.key === "Escape") setEditing(null);
                              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                                event.preventDefault();
                                void save(message);
                              }
                            }}
                            className="min-h-16"
                          />
                          {problem && (
                            <p role="alert" className="text-[13px] text-danger">
                              {problem}
                            </p>
                          )}
                          <div className="flex gap-2">
                            <Button type="submit" size="sm" loading={saving} disabled={!draft.trim()}>
                              Save
                            </Button>
                            <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(null)}>
                              Cancel
                            </Button>
                          </div>
                        </form>
                      ) : message.deleted ? (
                        <p key={message.id} className="text-[14px] italic leading-[24px] text-ink-3">
                          Message deleted{message.deleted_by && message.deleted_by !== run.sender ? ` by ${message.deleted_by}` : ""}
                        </p>
                      ) : (
                        <div key={message.id} className={cn("group flex max-w-full items-start gap-2", run.own && "flex-row-reverse")}>
                          <p
                            className={cn(
                              "min-w-0 whitespace-pre-wrap break-words text-[15px] leading-[24px]",
                              run.own ? "text-ink" : "text-ink-2",
                              fresh.has(message.id) && "animate-[rise-in_320ms_var(--ease-soft)_both]",
                            )}
                          >
                            <MessageText text={message.content} people={people} />
                            {message.edited_at && (
                              <span className="ml-1.5 text-[12px] text-ink-3" title={`Edited by ${message.edited_by ?? "someone"}, ${formatTime(message.edited_at)}`}>
                                (edited{message.edited_by && message.edited_by !== run.sender ? ` by ${message.edited_by}` : ""})
                              </span>
                            )}
                          </p>
                          {message.can_edit && (
                            <button
                              type="button"
                              onClick={() => begin(message)}
                              aria-label="Edit your message"
                              title="Edit your message"
                              className="mt-1 shrink-0 rounded-[6px] p-1 text-ink-3 opacity-0 transition-opacity duration-150 hover:text-ink focus-visible:opacity-100 group-hover:opacity-100 group-focus-within:opacity-100 [@media(hover:none)]:opacity-100"
                            >
                              <Pencil aria-hidden="true" className="size-3.5" strokeWidth={1.5} />
                            </button>
                          )}
                          {message.can_delete && (
                            <button
                              type="button"
                              onClick={() => void remove(message, run.own ? "You" : run.sender)}
                              aria-label={run.own ? "Delete your message" : `Delete ${run.sender}'s message`}
                              title={run.own ? "Delete your message" : `Delete ${run.sender}'s message`}
                              className="mt-1 shrink-0 rounded-[6px] p-1 text-ink-3 opacity-0 transition-opacity duration-150 hover:text-danger focus-visible:opacity-100 group-hover:opacity-100 group-focus-within:opacity-100 [@media(hover:none)]:opacity-100"
                            >
                              <Trash2 aria-hidden="true" className="size-3.5" strokeWidth={1.5} />
                            </button>
                          )}
                        </div>
                      ),
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </li>
      ))}
    </ol>
  );
}
