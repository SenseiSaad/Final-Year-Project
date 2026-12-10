"use client";

import { useLanguage } from "@/lib/i18n";

const STACK = [
  "Next.js 16",
  "React 19",
  "TypeScript",
  "Tailwind CSS",
  "Django 5",
  "Django REST Framework",
  "SimpleJWT",
  "PostgreSQL",
  "Google Gemini",
  "Ollama",
  "BM25",
  "NumPy cosine similarity",
  "Tesseract OCR",
  "python-docx",
  "python-pptx",
  "Google Calendar API",
  "SMTP",
  "Docker",
  "GitHub Actions",
];

/* The stack as one static row of names. It used to scroll continuously; a fixed row is easier to read. */
export function TechMarquee() {
  const { t } = useLanguage();
  return (
    <section aria-labelledby="stack-title" className="container-page py-14">
      <h2 id="stack-title" className="text-center text-[13px] text-ink-3">
        {t("Built on open, well-understood technology")}
      </h2>
      <ul className="mt-6 flex flex-wrap justify-center gap-2.5">
        {STACK.map((name) => (
          <li key={name} className="flex h-9 items-center rounded-[10px] border border-line bg-surface px-3.5 font-mono text-[12px] text-ink-2">
            {name}
          </li>
        ))}
      </ul>
    </section>
  );
}
