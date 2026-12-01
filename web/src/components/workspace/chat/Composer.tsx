"use client";

import { ArrowUp } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";
import { cn } from "@/lib/cn";

import { RoleBadge } from "../RoleBadge";
import type { MentionOption } from "./mentions";

/*
  Message box pinned to the bottom of a pane. Enter sends, Shift+Enter adds a line.
  `onSend` may return a promise; the draft is cleared unless it resolves to false.
  While `busy` the text is read-only (so focus stays put) and the button says why.
*/
export function Composer({
  id,
  label,
  placeholder,
  sendLabel = "Send",
  busyLabel = "Sending",
  busy = false,
  maxLength = 4000,
  onSend,
  mentions,
  onTyping,
  className,
}: {
  id: string;
  label: string;
  placeholder: string;
  sendLabel?: string;
  busyLabel?: string;
  busy?: boolean;
  maxLength?: number;
  onSend: (text: string) => boolean | void | Promise<boolean | void>;
  /** People (and the assistant) that typing @ offers */
  mentions?: MentionOption[];
  /** Called as the person types, so others can be told */
  onTyping?: () => void;
  className?: string;
}) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const [caret, setCaret] = useState(0);
  const [active, setActive] = useState(0);
  const [dismissed, setDismissed] = useState(false);

  // The @word being typed right before the caret, and who it could mean
  const typing = /(^|\s)@([\w.-]*)$/.exec(value.slice(0, caret));
  const query = typing ? typing[2].toLowerCase() : null;
  const options =
    mentions && query !== null && !dismissed
      ? mentions.filter((m) => m.handle.toLowerCase().startsWith(query) || m.label.toLowerCase().split(" ").some((w) => w.startsWith(query))).slice(0, 6)
      : [];
  const open = options.length > 0;
  const current = Math.min(active, options.length - 1);

  function pick(option: MentionOption) {
    if (!typing) return;
    const start = caret - typing[2].length - 1;
    const next = `${value.slice(0, start)}@${option.handle} ${value.slice(caret)}`;
    const position = start + option.handle.length + 2;
    setValue(next);
    setDismissed(false);
    requestAnimationFrame(() => {
      ref.current?.focus();
      ref.current?.setSelectionRange(position, position);
      setCaret(position);
    });
  }

  function resize(el: HTMLTextAreaElement) {
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }

  async function submit() {
    const text = value.trim();
    if (!text || busy) return;
    const result = await onSend(text);
    if (result === false) return;
    setValue("");
    if (ref.current) ref.current.style.height = "";
  }

  return (
    <form
      data-tip="composer"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
      className={className}
    >
      <div className="relative flex items-end gap-1.5 rounded-[16px] border border-line-strong p-1.5 transition-colors duration-150 focus-within:border-ink hover:border-ink-3 focus-within:hover:border-ink">
        {open && (
          <ul
            id={`${id}-mentions`}
            role="listbox"
            aria-label="Mention"
            className="absolute inset-x-0 bottom-full z-10 mb-2 max-h-64 overflow-y-auto rounded-[12px] border border-line-strong bg-surface p-1 shadow-[var(--shadow-window)]"
          >
            {options.map((option, index) => (
              <li
                key={option.handle}
                id={`${id}-mention-${index}`}
                role="option"
                aria-selected={index === current}
                onMouseDown={(event) => {
                  event.preventDefault();
                  pick(option);
                }}
                onMouseEnter={() => setActive(index)}
                className={cn("flex cursor-pointer items-center gap-2 rounded-[8px] px-2.5 py-2 text-[14px]", index === current && "bg-hover")}
              >
                <span className="truncate font-medium">{option.label}</span>
                <span className="truncate font-mono text-[12px] text-ink-3">@{option.handle}</span>
                {option.hint && <span className="hidden truncate text-[12px] text-ink-3 sm:inline">{option.hint}</span>}
                <RoleBadge role={option.role} className="ml-auto" />
              </li>
            ))}
          </ul>
        )}
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        <textarea
          id={id}
          ref={ref}
          rows={1}
          value={value}
          maxLength={maxLength}
          readOnly={busy}
          aria-busy={busy}
          placeholder={placeholder}
          role={mentions ? "combobox" : undefined}
          aria-expanded={mentions ? open : undefined}
          aria-controls={open ? `${id}-mentions` : undefined}
          aria-activedescendant={open ? `${id}-mention-${current}` : undefined}
          aria-autocomplete={mentions ? "list" : undefined}
          onChange={(event) => {
            setValue(event.target.value);
            setCaret(event.target.selectionStart);
            setActive(0);
            setDismissed(false);
            resize(event.target);
            if (event.target.value.trim()) onTyping?.();
          }}
          onSelect={(event) => setCaret(event.currentTarget.selectionStart)}
          onKeyDown={(event) => {
            if (open) {
              if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                setActive((current + (event.key === "ArrowDown" ? 1 : options.length - 1)) % options.length);
                return;
              }
              if ((event.key === "Enter" && !event.nativeEvent.isComposing) || event.key === "Tab") {
                event.preventDefault();
                pick(options[current]);
                return;
              }
              if (event.key === "Escape") {
                event.preventDefault();
                setDismissed(true);
                return;
              }
            }
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              void submit();
            }
          }}
          className={cn(
            "max-h-40 min-h-10 min-w-0 flex-1 resize-none bg-transparent px-3 py-2.5 text-[15px] leading-[20px] text-ink placeholder:text-ink-3 focus:outline-none",
            busy && "text-ink-2",
          )}
        />
        <Button type="submit" size="icon" disabled={busy || !value.trim()} aria-label={busy ? busyLabel : sendLabel} title={busy ? busyLabel : sendLabel}>
          {busy ? <Spinner className="size-[18px]" /> : <ArrowUp className="size-[18px]" strokeWidth={1.5} />}
        </Button>
      </div>
      <p className="mt-2 hidden px-1 text-[12px] leading-[16px] text-ink-3 sm:block">Enter to send, Shift and Enter for a new line</p>
    </form>
  );
}
