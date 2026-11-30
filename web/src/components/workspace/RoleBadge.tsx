import { Sparkles } from "lucide-react";

import { cn } from "@/lib/cn";
import type { RoleRef } from "@/lib/workspace-api";

import { Tag } from "./ui";

/* The role beside a name. Owner and Admin are filled so authority is easy to spot; every other role is outlined. */
export function RoleBadge({ role, className }: { role: RoleRef | null | undefined; className?: string }) {
  if (!role) return null;
  const authority = role.code === "owner" || role.code === "admin";
  return (
    <Tag tone={authority ? "strong" : "neutral"} className={cn("h-5 shrink-0 gap-1 rounded-[5px] px-1.5 text-[11px]", className)}>
      {role.code === "assistant" && <Sparkles aria-hidden="true" className="size-3" strokeWidth={1.75} />}
      {role.name}
    </Tag>
  );
}
