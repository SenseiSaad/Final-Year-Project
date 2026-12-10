"use client";

import { ArrowRight, CalendarCheck, FileText, Languages, QrCode, ShieldCheck, Files, type LucideIcon } from "lucide-react";

import { useLanguage } from "@/lib/i18n";

import { SectionHead } from "./SectionHead";

/*
  The everyday office problems this project was started for (the proposal's background), each next to what the
  workspace does about it. Nothing here repeats the product tour: that shows how answers are grounded, this says why.
*/

type Row = { icon: LucideIcon; today: string; now: string };

const ROWS: Row[] = [
  {
    icon: Files,
    today: "Rules sit in email, shared drives and paper binders. People ask HR or a colleague, and get different answers.",
    now: "One library. Ask a question and get an answer from the current file, with the file and passage named.",
  },
  {
    icon: Languages,
    today: "Keyword search misses a Roman Urdu question about an English policy.",
    now: "Search also matches meaning, so a question in Roman Urdu finds the right English passage and is answered in Roman Urdu.",
  },
  {
    icon: FileText,
    today: "A leave application is typed, printed and signed by hand.",
    now: "Say you need leave in the chat. A Word application is filled from your profile, ready to download.",
  },
  {
    icon: CalendarCheck,
    today: "Meetings are arranged over chat and email, and nobody is sure who agreed.",
    now: "Ask for a meeting. A Google Calendar event is created and each person gets an email.",
  },
  {
    icon: QrCode,
    today: "Attendance is a paper register or a biometric machine that knows nothing about staff accounts.",
    now: "Staff scan the office QR code to check in. Absences are counted and strikes are applied automatically.",
  },
  {
    icon: ShieldCheck,
    today: "Anyone with the folder can open it. Passwords get pasted into chat. Nobody can show who did what.",
    now: "Each person sees only their files, risky messages are flagged, and every action is written to a log that shows any edit.",
  },
];

export function Problems() {
  const { t } = useLanguage();
  return (
    <section id="capabilities" aria-labelledby="capabilities-title" className="relative isolate py-28 md:py-36">
      <div className="container-page">
        <SectionHead
          id="capabilities-title"
          title="The office work it takes over"
          lead="Six everyday problems in small companies, and what changes when the work happens in one place."
        />
        <div className="mt-16">
          <div aria-hidden="true" className="hidden grid-cols-[minmax(0,1fr)_40px_minmax(0,1fr)] gap-6 px-6 pb-3 text-[13px] text-ink-3 md:grid">
            <span>{t("Today")}</span>
            <span />
            <span>{t("With DocuTrust AI")}</span>
          </div>
          <ul className="grid gap-3">
            {ROWS.map((row) => (
              <li
                key={row.today}
                data-reveal
                className="group grid items-center gap-4 rounded-[16px] bg-surface p-6 transition-colors duration-300 ease-soft hover:bg-raised md:grid-cols-[minmax(0,1fr)_40px_minmax(0,1fr)] md:gap-6"
              >
                <p className="text-[15px] leading-[24px] text-ink-3">
                  <span className="mb-2 block text-[12px] text-ink-3 md:hidden">{t("Today")}</span>
                  {t(row.today)}
                </p>
                <span className="grid size-10 place-items-center rounded-full bg-accent-soft text-accent transition-transform duration-500 ease-soft group-hover:translate-x-1 max-md:rotate-90 max-md:justify-self-start">
                  <ArrowRight className="size-4" strokeWidth={1.5} />
                </span>
                <div className="flex items-start gap-3">
                  <row.icon className="mt-0.5 size-[18px] shrink-0 text-accent" strokeWidth={1.5} />
                  <p className="text-[15px] leading-[24px] text-ink">
                    <span className="mb-2 block text-[12px] text-ink-3 md:hidden">{t("With DocuTrust AI")}</span>
                    {t(row.now)}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
