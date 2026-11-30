"use client";

import { Users } from "lucide-react";

import { cn } from "@/lib/cn";
import { formatWhen, type AuditPerson } from "@/lib/workspace-api";

import { Avatar, Tag } from "../ui";

/* The left column of the Activity page: everyone, then each person. Selecting one opens their timeline on the right. */
export function PeopleList({ people, total, selectedId, onSelect }: { people: AuditPerson[]; total: number | undefined; selectedId: number | null; onSelect: (person: AuditPerson | null) => void }) {
  return (
    <nav aria-label="People" className="overflow-hidden rounded-[16px] border border-line bg-surface">
      <ul className="max-h-[calc(100dvh-14rem)] overflow-y-auto">
        <li className="border-b border-line">
          <button
            type="button"
            aria-pressed={selectedId === null}
            onClick={() => onSelect(null)}
            className={cn("flex w-full items-center gap-3 px-4 py-3 text-left transition-colors duration-150", selectedId === null ? "bg-raised" : "hover:bg-deep")}
          >
            <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-full bg-raised text-ink-2">
              <Users className="size-4" strokeWidth={1.5} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-[14px] font-medium">Everyone</span>
              <span className="block text-[12px] leading-5 text-ink-3">All activity in the workspace</span>
            </span>
            {total !== undefined && <span className="text-[13px] tabular-nums text-ink-3">{total}</span>}
          </button>
        </li>
        {people.map((person) => {
          const selected = person.id === selectedId;
          return (
            <li key={person.id} className="border-b border-line last:border-b-0">
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onSelect(person)}
                className={cn("flex w-full items-center gap-3 px-4 py-3 text-left transition-colors duration-150", selected ? "bg-raised" : "hover:bg-deep")}
              >
                <Avatar name={person.display_name} />
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-2">
                    <span className="truncate text-[14px] font-medium">{person.display_name}</span>
                    {person.status !== "active" && <Tag tone="danger">{person.status === "frozen" ? "Frozen" : "Paused"}</Tag>}
                  </span>
                  <span className="block truncate text-[12px] leading-5 text-ink-3">
                    {person.role.name} · {person.last_active ? formatWhen(person.last_active) : "No activity"}
                  </span>
                </span>
                <span className="text-[13px] tabular-nums text-ink-3">{person.events}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
