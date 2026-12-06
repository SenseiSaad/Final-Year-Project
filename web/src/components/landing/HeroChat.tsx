"use client";

import { ArrowUp, Maximize2, Upload, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { Mark } from "@/components/site/Logo";
import { TransitionLink } from "@/components/motion/TransitionLink";
import { Modal } from "@/components/ui/Modal";
import { buttonStyles } from "@/components/ui/Button";
import { cn } from "@/lib/cn";
import { ApiError, apiRequest, errorMessage, streamChat, type ChatMessage, type ChatThread, type DocumentItem } from "@/lib/workspace-api";

import { AskPreview } from "./AskPreview";

/*
  The chat on the home page. It only works for someone who has an account and at least one document, because every answer comes from
  that person's own files. Everyone else sees the sample and what to do next. The conversation lives here, so the larger window opens
  on the same chat.
*/

type Access = "checking" | "out" | "empty" | "ready";
type Turn = { role: "user" | "assistant"; text: string; sources?: string[]; failed?: boolean };

const stripSourceMarkers = (text: string) => text.replace(/[ \t]*\[Source \d+\]/gi, "").trim();

function useAccess(): Access {
  const [access, setAccess] = useState<Access>("checking");
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        await apiRequest("/auth/me/", {});
        const { documents } = await apiRequest<{ documents: DocumentItem[] }>("/documents/", {});
        if (live) setAccess(documents.length ? "ready" : "empty");
      } catch {
        // Not signed in, or the server cannot be reached: either way the sample is shown
        if (live) setAccess("out");
      }
    })();
    return () => {
      live = false;
    };
  }, []);
  return access;
}

function useLiveChat() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [stream, setStream] = useState("");
  const [pending, setPending] = useState(false);
  const thread = useRef<number | null>(null);

  const send = useCallback(async (question: string) => {
    setTurns((t) => [...t, { role: "user", text: question }]);
    setStream("");
    setPending(true);
    let finished = false;
    try {
      if (thread.current === null) {
        const made = await apiRequest<{ thread: ChatThread }>("/chats/", { method: "POST", json: {} });
        thread.current = made.thread.id;
      }
      await streamChat(thread.current, { question, provider: "", model: "" }, (event) => {
        if (event.event === "token") setStream((text) => text + event.data.t);
        else if (event.event === "done") {
          finished = true;
          const answer = event.data.messages.find((m: ChatMessage) => m.role === "assistant");
          if (answer) {
            const sources = [...new Set(answer.citations.map((c) => c.title))];
            setTurns((t) => [...t, { role: "assistant", text: stripSourceMarkers(answer.content), sources }]);
          }
        } else if (event.event === "error") {
          throw new ApiError(event.data.error, event.data.status ?? 500);
        }
      });
      if (!finished) throw new ApiError("The answer stopped before it finished. Try again.", 0);
    } catch (failure) {
      setTurns((t) => [...t, { role: "assistant", text: errorMessage(failure), failed: true }]);
    } finally {
      setStream("");
      setPending(false);
    }
  }, []);

  return { turns, stream, pending, send };
}

function Conversation({ chat, expanded, onToggle }: { chat: ReturnType<typeof useLiveChat>; expanded: boolean; onToggle: () => void }) {
  const [text, setText] = useState("");
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [chat.turns, chat.stream]);

  function submit(event: FormEvent) {
    event.preventDefault();
    const question = text.trim();
    if (!question || chat.pending) return;
    setText("");
    void chat.send(question);
  }

  return (
    <div className={cn("flex min-h-0 flex-col", expanded ? "h-full" : "h-[420px]")}>
      <div className="flex h-12 shrink-0 items-center justify-between border-b border-line px-5">
        <span className="text-[13px] font-medium">Ask your documents</span>
        <div className="flex items-center gap-1">
          <TransitionLink href="/workspace/chat" className="hidden h-8 items-center rounded-[8px] px-2.5 text-[13px] text-ink-3 hover:bg-hover hover:text-ink sm:inline-flex">
            Open full chat
          </TransitionLink>
          <button
            type="button"
            onClick={onToggle}
            aria-label={expanded ? "Close the larger window" : "Open the chat in a larger window"}
            title={expanded ? "Close" : "Expand"}
            className="grid size-8 place-items-center rounded-[8px] text-ink-2 transition-colors hover:bg-hover hover:text-ink"
          >
            {expanded ? <X className="size-4" strokeWidth={1.5} /> : <Maximize2 className="size-4" strokeWidth={1.5} />}
          </button>
        </div>
      </div>

      <div ref={scroller} className="min-h-0 flex-1 space-y-5 overflow-y-auto overscroll-contain p-5 sm:p-6" aria-live="polite">
        {chat.turns.length === 0 && !chat.pending && (
          <p className="text-[14px] leading-[22px] text-ink-3">Ask a question about the files you uploaded. Each answer lists the files it came from.</p>
        )}
        {chat.turns.map((turn, i) => (
          <div key={i} className="flex gap-3">
            {turn.role === "user" ? (
              <span className="grid size-7 shrink-0 place-items-center rounded-[8px] border border-line-strong font-mono text-[12px]" aria-label="You">U</span>
            ) : (
              <Mark className="size-7 shrink-0" />
            )}
            <div className="min-w-0 flex-1 pt-0.5">
              <p className={cn("whitespace-pre-wrap text-[15px] leading-[25px]", turn.role === "user" ? "text-ink" : turn.failed ? "text-danger" : "text-ink-2")}>{turn.text}</p>
              {turn.sources && turn.sources.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-2" aria-label="Source files">
                  {turn.sources.map((name) => (
                    <li key={name} className="cite">{name}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ))}
        {chat.pending && (
          <div className="flex gap-3">
            <Mark className="size-7 shrink-0" />
            <p className="min-w-0 flex-1 whitespace-pre-wrap pt-0.5 text-[15px] leading-[25px] text-ink-2">
              {stripSourceMarkers(chat.stream) || <span className="font-mono text-[12px] text-ink-3">Searching documents you can open</span>}
            </p>
          </div>
        )}
      </div>

      <form onSubmit={submit} className="flex shrink-0 items-end gap-2 border-t border-line p-3">
        <label htmlFor={expanded ? "hero-chat-big" : "hero-chat"} className="sr-only">Your question</label>
        <textarea
          id={expanded ? "hero-chat-big" : "hero-chat"}
          rows={1}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit(e);
            }
          }}
          placeholder="Ask in English or Roman Urdu"
          className="max-h-32 min-h-10 flex-1 resize-none rounded-[10px] border border-line-strong bg-transparent px-3 py-2 text-[15px] leading-6 outline-none focus-visible:border-ink"
        />
        <button
          type="submit"
          disabled={!text.trim() || chat.pending}
          aria-label="Send"
          className="grid size-10 shrink-0 place-items-center rounded-[10px] bg-ink text-on-ink transition-opacity disabled:opacity-40"
        >
          <ArrowUp className="size-4" strokeWidth={1.75} />
        </button>
      </form>
    </div>
  );
}

function Prompt({ access }: { access: "out" | "empty" }) {
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-line-strong bg-surface px-4 py-3">
      <p className="min-w-0 flex-1 text-[14px] leading-[22px] text-ink-2">
        {access === "out" ? "This is a sample. Create an account and upload a document to ask your own questions here." : "You are signed in. Upload your first document to start asking questions."}
      </p>
      {access === "out" ? (
        <div className="flex gap-2">
          <TransitionLink href="/login" className={buttonStyles({ variant: "secondary" })}>Sign in</TransitionLink>
          <TransitionLink href="/signup" className={buttonStyles({})}>Create account</TransitionLink>
        </div>
      ) : (
        <TransitionLink href="/workspace/documents?upload=1" className={buttonStyles({})}>
          <Upload className="size-4" strokeWidth={1.5} />
          Upload a document
        </TransitionLink>
      )}
    </div>
  );
}

export function HeroChat() {
  const access = useAccess();
  const chat = useLiveChat();
  const [big, setBig] = useState(false);

  if (access === "ready") {
    return (
      <>
        <div className="overflow-hidden rounded-[20px] border border-line-strong bg-surface shadow-window">
          <Conversation chat={chat} expanded={false} onToggle={() => setBig(true)} />
        </div>
        <Modal open={big} onClose={() => setBig(false)} label="Chat" className="h-[min(760px,90dvh)] w-[min(960px,94vw)]">
          <div className="h-full overflow-hidden rounded-[20px] border border-line-strong bg-surface shadow-window">
            <Conversation chat={chat} expanded onToggle={() => setBig(false)} />
          </div>
        </Modal>
        <p className="mt-3 text-center text-[12px] text-ink-3 xl:text-left">
          Answers come only from the files you may open.
        </p>
      </>
    );
  }
  return (
    <>
      <AskPreview />
      {access === "checking" ? <p className="mt-3 text-center text-[12px] text-ink-3 xl:text-left">Sample documents. Press a file name to see what was taken from it.</p> : <Prompt access={access} />}
    </>
  );
}
