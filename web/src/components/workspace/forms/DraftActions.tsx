"use client";

import { Copy, Download, FileText } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { downloadFromApi, errorMessage } from "@/lib/workspace-api";

import { useWorkspace } from "../WorkspaceContext";

function fileName(title: string, extension: string) {
  const base = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 60);
  return `${base || "draft"}.${extension}`;
}

/* Copy and download buttons for a drafted form, letter or email */
export function DraftActions({ title, text }: { title: string; text: string }) {
  const { persona } = useWorkspace();
  const { notify } = useToast();
  const [busy, setBusy] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      notify("Copied");
    } catch {
      notify("Could not copy. Select the text and copy it by hand.", "error");
    }
  }

  function downloadText() {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName(title, "txt");
    link.click();
    URL.revokeObjectURL(url);
  }

  async function downloadDocx() {
    setBusy(true);
    try {
      await downloadFromApi("/forms/docx/", fileName(title, "docx"), persona, { text });
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-wrap gap-2">
      <Button variant="secondary" size="sm" onClick={() => void copy()}>
        <Copy className="size-4" strokeWidth={1.5} />
        Copy
      </Button>
      <Button variant="secondary" size="sm" onClick={downloadText}>
        <Download className="size-4" strokeWidth={1.5} />
        Download .txt
      </Button>
      <Button variant="secondary" size="sm" loading={busy} onClick={() => void downloadDocx()}>
        {!busy && <FileText className="size-4" strokeWidth={1.5} />}
        Download .docx
      </Button>
    </div>
  );
}
