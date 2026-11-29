"use client";

import { useLanguage } from "@/lib/i18n";

export function SectionHead({ id, title, lead, className = "" }: { id: string; title: string; lead?: string; className?: string }) {
  const { t } = useLanguage();
  return (
    <div className={`max-w-[44rem] ${className}`}>
      <h2 id={id} data-reveal className="h2">
        {t(title)}
      </h2>
      {lead && (
        <p data-reveal className="lead mt-5">
          {t(lead)}
        </p>
      )}
    </div>
  );
}
