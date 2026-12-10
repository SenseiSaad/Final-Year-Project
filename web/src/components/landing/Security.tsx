"use client";

import { Cloud, FileText, Filter, KeyRound, Link2, UserRoundCog } from "lucide-react";

import { useLanguage } from "@/lib/i18n";

import { SectionHead } from "./SectionHead";

export function Security({ maxFileMb }: { maxFileMb: number }) {
  const { lang, t } = useLanguage();
  const items = [
    {
      icon: Cloud,
      title: "The right model for each job",
      text: "Private mode keeps questions about your documents on your own server through Ollama. The hosted beta uses Google Gemini for every job, including document questions and team rooms with the AI assistant on. Every send to a cloud model is logged.",
    },
    {
      icon: Filter,
      title: "Permissions come first",
      text: "Passages are filtered by role, department and explicit scopes before ranking, so a model only receives text the person could open anyway.",
    },
    {
      icon: Link2,
      title: "Hash-chained audit",
      text: "Searches, uploads, shares and more are recorded with SHA-256 links and verified on the server. It exposes edits to the log; it is not externally anchored storage.",
    },
    {
      icon: KeyRound,
      title: "Keys stay on the server",
      text: "Provider credentials live in the Django environment. The browser never sees them, and an unconfigured provider says so instead of failing silently.",
    },
    {
      icon: FileText,
      title: "Supported files",
      text: `PDF, Word (.docx), PowerPoint (.pptx), Markdown, plain text and images, up to ${maxFileMb} MB each. Scanned PDFs and images are read with Tesseract OCR.`,
    },
    {
      icon: UserRoundCog,
      title: "Separate workspaces",
      text: "Every workspace is isolated from the others, and people join only by invitation or an account an administrator creates. This is a prototype: use test documents until it has been reviewed.",
    },
  ];

  return (
    <section id="security" aria-labelledby="security-title" className="border-y border-line bg-deep py-28 md:py-36">
      <div className="container-page grid gap-14 lg:grid-cols-[minmax(0,4fr)_minmax(0,7fr)] lg:gap-20">
        <div className="lg:sticky lg:top-28 lg:self-start">
          <SectionHead
            id="security-title"
            title="What stays where"
            lead="Plain statements about where your questions go and what the demo does and does not protect."
          />
        </div>
        <ul className="grid gap-x-10 gap-y-12 sm:grid-cols-2">
          {items.map((item) => (
            <li key={item.title} data-reveal>
              <span className="grid size-10 place-items-center rounded-[10px] bg-accent-soft text-accent">
                <item.icon className="size-[18px]" strokeWidth={1.5} />
              </span>
              <h3 className="mt-5 text-[17px] font-medium tracking-[-0.005em]">{t(item.title)}</h3>
              <p className="mt-2 text-[14px] leading-[23px] text-ink-2">
                {item.title === "Supported files" && lang === "ur"
                  ? `PDF, Word (.docx), PowerPoint (.pptx), Markdown, plain text aur images, har ek ${maxFileMb} MB tak. Scanned PDFs aur images Tesseract OCR se parhi jati hain.`
                  : t(item.text)}
              </p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
