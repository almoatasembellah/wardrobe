"use client";

import { useRef, useState } from "react";

import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";

type Discount = { code: string; note: string | null; note_ar: string | null };

/** The brand's partner code, with a copy button that also works on plain-http LAN addresses
 *  (no Clipboard API there): it falls back to selecting the code so the shopper can copy it. */
export function DiscountCode({ discount, locale }: { discount: Discount; locale: Locale }) {
  const d = t(locale).discount;
  const [copied, setCopied] = useState(false);
  const codeRef = useRef<HTMLElement>(null);
  const note = localized(locale, discount.note ?? "", discount.note_ar);

  const copy = async () => {
    try {
      if (!navigator.clipboard) throw new Error("no clipboard");
      await navigator.clipboard.writeText(discount.code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      const el = codeRef.current;
      if (!el) return;
      const range = document.createRange();
      range.selectNodeContents(el);
      const sel = window.getSelection();
      sel?.removeAllRanges();
      sel?.addRange(range);
    }
  };

  return (
    <section aria-label={d.title} className="flex flex-wrap items-center gap-3 rounded-[var(--radius-m)] border border-dashed border-ink/25 bg-card px-4 py-3">
      {/* Text takes its own line when the box is narrow (phones); code + button sit below. */}
      <div className="min-w-0 flex-[1_1_16rem]">
        <p className="text-sm font-medium text-ink">
          {d.title}
          {note && <span className="text-ink-soft"> · {note}</span>}
        </p>
        <p className="text-xs text-ink-muted">{d.hint}</p>
      </div>
      <code ref={codeRef} dir="ltr" className="shrink-0 select-all rounded-full bg-surface px-3 py-1.5 font-mono text-[15px] tracking-[0.08em] text-ink">
        {discount.code}
      </code>
      <button type="button" onClick={copy} className="btn btn-ghost min-h-[44px]" aria-live="polite">
        {copied ? d.copied : d.copy}
      </button>
    </section>
  );
}
