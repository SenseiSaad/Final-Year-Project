"use client";

import { ShieldAlert, X } from "lucide-react";
import { useCallback, useState } from "react";

import { Button } from "@/components/ui/Button";
import { useResource } from "@/hooks/useResource";
import type { AuditPerson } from "@/lib/workspace-api";

import { EventFeed } from "../audit/EventFeed";
import { PeopleTable } from "../audit/PeopleTable";
import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

/* Everything the signed-in person has done here. Open to every role and only ever shows their own actions. */
export function MyActivity() {
  return (
    <Page>
      <PageHeader title="My activity" description="Your questions, uploads, messages and other actions in this workspace, newest first." />
      <section aria-label="Your activity" className="mt-8">
        <EventFeed path="/activity/" showActor={false} version={0} brokenSequence={null} />
      </section>
    </Page>
  );
}

type Summary = { people: AuditPerson[] };

/* For Owners and Admins: pick a member and read everything they did. Managers see themselves and their team. */
export function MemberActivity() {
  const { boot } = useWorkspace();
  if (!boot) {
    return (
      <Page>
        <PageHeader title="Member activity" />
        <Card className="mt-8 p-2" aria-busy="true">
          <Skeleton className="h-20" />
        </Card>
      </Page>
    );
  }
  if (!boot.capabilities.view_audit) {
    return (
      <Page>
        <PageHeader title="Member activity" />
        <Card className="mt-8">
          <EmptyState icon={ShieldAlert} title="Member activity is restricted" text="Your role does not hold the audit permission." />
        </Card>
      </Page>
    );
  }
  return <People />;
}

function People() {
  const { request } = useWorkspace();
  const [person, setPerson] = useState<AuditPerson | null>(null);
  const load = useCallback((signal: AbortSignal) => request<Summary>("/audit/summary/", { signal }), [request]);
  const { data, error, reload } = useResource(load);

  return (
    <Page>
      <PageHeader title="Member activity" description="Choose a member to see everything they did in this workspace. Opening someone's timeline is recorded in the audit log." />
      {error && !data && <div className="mt-8"><ErrorNote message={error} onRetry={reload} /></div>}
      {!data && !error && <Skeleton className="mt-8 h-32 rounded-[16px]" />}
      {data && (
        <div className="mt-8 grid gap-8">
          <PeopleTable people={data.people} selectedId={person?.id ?? null} onOpen={setPerson} />
          {person && (
            <section aria-labelledby="member-timeline">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 id="member-timeline" className="text-[16px] font-medium">Entries by {person.display_name}</h2>
                  <p className="mt-1 text-[14px] text-ink-2">
                    {person.role.name} · {person.department?.name ?? "No department"} · {person.searches} searches, {person.uploads} uploads, {person.shares} shares
                  </p>
                </div>
                <Button variant="secondary" size="sm" onClick={() => setPerson(null)}>
                  <X className="size-4" strokeWidth={1.5} />
                  Close
                </Button>
              </div>
              <EventFeed key={`person-${person.id}`} path={`/audit/users/${person.id}/`} showActor={false} version={0} brokenSequence={null} />
            </section>
          )}
        </div>
      )}
    </Page>
  );
}
