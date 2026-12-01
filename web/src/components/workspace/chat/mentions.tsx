import { Sparkles } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";
import type { Member, RoleRef } from "@/lib/workspace-api";

/* The assistant answers to any of these (the server accepts the same words). */
export const ASSISTANT_HANDLE = /^(?:docutrust[_-]?ai|docutrust|assistant|gemini|bot|ai)$/i;
const TOKEN = /(?<![\w@.])(@[\w.-]+?)(?=[.,;:!?]*(?:\s|$))/g;

export type MentionOption = { handle: string; label: string; role: RoleRef | null; hint?: string; assistant?: boolean };

export function mentionOptions(people: Member[], assistantOn: boolean, restrictTo: number[] | null, selfId: number): MentionOption[] {
  // Nobody needs to mention themselves
  const list: MentionOption[] = people
    .filter((p) => p.id !== selfId && (!restrictTo || restrictTo.includes(p.id)))
    .map((p) => ({ handle: p.username, label: p.display_name, role: { code: p.role.code, name: p.role.name } }));
  return assistantOn ? [{ handle: "ai", label: "DocuTrust AI", role: { code: "assistant", name: "AI" }, hint: "Ask, summarise or take notes", assistant: true }, ...list] : list;
}

/* Message text with @mentions shown as chips. People are matched by username; unknown handles stay plain text. */
export function MessageText({ text, people }: { text: string; people: Member[] }): ReactNode {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(TOKEN)) {
    const handle = match[1].slice(1);
    const index = match.index ?? 0;
    const person = people.find((p) => p.username.toLowerCase() === handle.toLowerCase());
    const assistant = ASSISTANT_HANDLE.test(handle);
    if (!person && !assistant) continue;
    if (index > last) parts.push(text.slice(last, index));
    parts.push(
      <span
        key={index}
        title={assistant ? "DocuTrust AI" : `${person!.display_name}, ${person!.role.name}`}
        className={cn(
          "inline-flex items-center gap-1 rounded-[6px] px-1.5 text-[14px] leading-[22px]",
          assistant || person!.role.code === "owner" || person!.role.code === "admin" ? "bg-ink text-on-ink" : "bg-hover text-ink",
        )}
      >
        {assistant && <Sparkles aria-hidden="true" className="size-3" strokeWidth={1.75} />}
        {assistant ? "AI" : person!.display_name}
      </span>,
    );
    last = index + match[0].length;
  }
  if (!parts.length) return text;
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}
