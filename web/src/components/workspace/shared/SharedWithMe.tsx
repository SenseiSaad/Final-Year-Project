"use client";

import { Download, FileText } from "lucide-react";
import { useCallback, useState } from "react";

import { useResource } from "@/hooks/useResource";
import { downloadFromApi, errorMessage, formatBytes, formatDateTime } from "@/lib/workspace-api";

import { Card, EmptyState, ErrorNote, Page, PageHeader, Skeleton } from "../ui";
import { useWorkspace } from "../WorkspaceContext";

type Shared = { id: number; title: string; filename: string; size_bytes: number; from: string; shared_by: string; shared_at: string; expires_at: string | null };

/* Documents people in other companies have shared with you. Read-only: you can download them and ask questions about them. */
export function SharedWithMe() {
  const { request } = useWorkspace();
  const load = useCallback((signal: AbortSignal) => request<{ documents: Shared[] }>("/shared/", { signal }).then((r) => r.documents), [request]);
  const { data, error, reload } = useResource(load);
  const [failure, setFailure] = useState<string | null>(null);

  return (
    <Page>
      <PageHeader title="Shared with me" description="Documents from other companies, shared with you. You can read and download them and ask the chat about them. You cannot change them." />
      {error && !data && <div className="mt-8"><ErrorNote message={error} onRetry={reload} /></div>}
      {failure && <div className="mt-6"><ErrorNote message={failure} /></div>}
      {!data && !error && <Skeleton className="mt-8 h-24 rounded-[16px]" />}
      {data && data.length === 0 && (
        <Card className="mt-8">
          <EmptyState icon={FileText} title="Nothing is shared with you" text="When someone in another company shares a document with you, it appears here until they stop sharing it or it expires." />
        </Card>
      )}
      {data && data.length > 0 && (
        <Card className="mt-8 divide-y divide-line">
          {data.map((doc) => (
            <div key={doc.id} className="flex items-center justify-between gap-4 px-5 py-4">
              <div className="min-w-0">
                <p className="truncate text-[15px] font-medium">{doc.title}</p>
                <p className="truncate font-mono text-[12px] text-ink-3">{doc.filename}</p>
                <p className="mt-1 text-[13px] text-ink-2">
                  From {doc.shared_by || "someone"} at {doc.from} · {formatBytes(doc.size_bytes)}
                  {doc.expires_at ? ` · until ${formatDateTime(doc.expires_at)}` : ""}
                </p>
              </div>
              <button
                type="button"
                aria-label={`Download ${doc.title}`}
                onClick={() => void downloadFromApi(`/shared/${doc.id}/file/`, doc.filename, "").catch((e) => setFailure(errorMessage(e)))}
                className="grid size-9 shrink-0 place-items-center rounded-[8px] text-ink-3 transition-colors hover:bg-hover hover:text-ink"
              >
                <Download className="size-4" strokeWidth={1.5} />
              </button>
            </div>
          ))}
        </Card>
      )}
    </Page>
  );
}
