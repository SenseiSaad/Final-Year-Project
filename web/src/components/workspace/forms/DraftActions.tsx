"use client";

import { Copy, Download, FileText, Mail } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { downloadFromApi, errorMessage, type Letterhead } from "@/lib/workspace-api";

import { useWorkspace } from "../WorkspaceContext";

function fileName(title: string, extension: string) {
  const base = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-+|-+$/g, "").slice(0, 60);
  return `${base || "draft"}.${extension}`;
}

/* The letterhead lines above and below the body, used for copy and .txt downloads */
export function withLetterhead(text: string, head: Letterhead) {
  const top = [head.name, head.address].filter(Boolean).join("\n");
  return [top && `${top}\n${"-".repeat(40)}`, text, head.footer && `\n${head.footer}`].filter(Boolean).join("\n\n");
}

/* A mail draft: the To and Subject lines go in the fields, the rest in the body */
function mailLink(text: string) {
  const lines = text.split("\n");
  const pick = (name: string) => lines.find((l) => l.toLowerCase().startsWith(`${name}:`))?.slice(name.length + 1).trim() ?? "";
  const to = pick("to");
  const subject = pick("subject");
  const body = lines.filter((l) => !/^(to|subject):/i.test(l)).join("\n").trim();
  const recipient = /@/.test(to) ? to : "";
  return { subject, body, href: (b: string) => `mailto:${encodeURIComponent(recipient)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(b)}` };
}

/* Copy, download and email buttons for a drafted form, letter or email */
const NO_HEAD: Letterhead = { name: "", address: "", footer: "" };

export function DraftActions({ title, text, letterhead = NO_HEAD, kind = "letter" }: { title: string; text: string; letterhead?: Letterhead; kind?: string }) {
  const { persona } = useWorkspace();
  const { notify } = useToast();
  const [busy, setBusy] = useState(false);
  const hasHead = kind !== "email" && Boolean(letterhead.name || letterhead.address || letterhead.footer);
  const full = hasHead ? withLetterhead(text, letterhead) : text;

  async function copy() {
    try {
      await navigator.clipboard.writeText(full);
      notify("Copied");
    } catch {
      notify("Could not copy. Select the text and copy it by hand.", "error");
    }
  }

  function downloadText() {
    const url = URL.createObjectURL(new Blob([full], { type: "text/plain;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName(title, "txt");
    link.click();
    URL.revokeObjectURL(url);
  }

  async function downloadDocx() {
    setBusy(true);
    try {
      await downloadFromApi("/forms/docx/", fileName(title, "docx"), persona, { text, letterhead: hasHead });
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setBusy(false);
    }
  }

  async function sendEmail() {
    const mail = mailLink(full);
    const href = mail.href(mail.body);
    if (href.length <= 1800) {
      window.location.href = href;
      return;
    }
    // Mail apps cut very long links, so the full text is copied and the draft opens with a short note
    try {
      await navigator.clipboard.writeText(mail.body);
      notify("The text is long, so it was copied. Paste it into the email.");
    } catch {
      notify("The text is too long to place in the email. Use Copy and paste it.", "error");
    }
    window.location.href = mail.href("Paste the copied text here.");
  }

  return (
    <div className="flex flex-wrap gap-2">
      <Button variant="secondary" size="sm" onClick={() => void copy()}>
        <Copy className="size-4" strokeWidth={1.5} />
        Copy
      </Button>
      <Button variant="secondary" size="sm" loading={busy} onClick={() => void downloadDocx()}>
        {!busy && <FileText className="size-4" strokeWidth={1.5} />}
        Download .docx
      </Button>
      <Button variant="secondary" size="sm" onClick={downloadText}>
        <Download className="size-4" strokeWidth={1.5} />
        Download .txt
      </Button>
      <Button variant="secondary" size="sm" onClick={() => void sendEmail()}>
        <Mail className="size-4" strokeWidth={1.5} />
        Send as email
      </Button>
    </div>
  );
}
