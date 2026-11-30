"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { fitId, type FitId } from "@/lib/deviceStore";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

type Key = "chest" | "waist" | "hip" | "shoulder" | "inseam" | "foot_length";
const FIELDS: { key: Key; label: "chest" | "waist" | "hip" | "shoulder" | "inseam" | "foot"; min: number; max: number }[] = [
  { key: "chest", label: "chest", min: 50, max: 200 },
  { key: "waist", label: "waist", min: 40, max: 200 },
  { key: "hip", label: "hip", min: 50, max: 220 },
  { key: "shoulder", label: "shoulder", min: 25, max: 70 },
  { key: "inseam", label: "inseam", min: 40, max: 110 },
  { key: "foot_length", label: "foot", min: 12, max: 35 },
];

/** Fit ID: measurements saved on this device only. */
export function FitIdForm({ locale }: { locale: Locale }) {
  const c = site(locale).fit;
  const router = useRouter();
  const params = useSearchParams();
  const saved = fitId.use();
  const [msg, setMsg] = useState<string | null>(null);
  // Re-create the form only when a Fit ID appears or is deleted (not on every save).
  return (
    <Editor
      key={saved ? "saved" : "empty"}
      saved={saved}
      msg={msg}
      setMsg={setMsg}
      onSaved={() => {
        const back = params.get("back");
        if (back && back.startsWith(`/${locale}/`)) router.push(back);
      }}
      c={c}
    />
  );
}

function Editor({
  saved,
  onSaved,
  msg,
  setMsg,
  c,
}: {
  saved: FitId | null;
  onSaved: () => void;
  msg: string | null;
  setMsg: (m: string | null) => void;
  c: ReturnType<typeof site>["fit"];
}) {
  const [values, setValues] = useState<Record<Key, string>>(() =>
    Object.fromEntries(FIELDS.map((f) => [f.key, saved?.[f.key] ? String(saved[f.key]) : ""])) as Record<Key, string>,
  );
  const [pref, setPref] = useState<FitId["fit"]>(saved?.fit ?? "regular");
  const [gender, setGender] = useState<FitId["gender"]>(saved?.gender);
  const [bad, setBad] = useState<Set<Key>>(new Set());

  const save = (e: React.FormEvent) => {
    e.preventDefault();
    const wrong = new Set<Key>();
    const out: FitId = { fit: pref, gender, savedAt: new Date().toISOString() };
    for (const f of FIELDS) {
      const raw = values[f.key].trim().replace(",", ".");
      if (!raw) continue;
      const n = Number(raw);
      if (!Number.isFinite(n) || n < f.min || n > f.max) wrong.add(f.key);
      else out[f.key] = n;
    }
    setBad(wrong);
    if (wrong.size) {
      setMsg(null);
      document.getElementById(`fit-${[...wrong][0]}`)?.focus();
      return;
    }
    if (!FIELDS.some((f) => out[f.key])) {
      setMsg(c.needOne);
      document.getElementById("fit-chest")?.focus();
      return;
    }
    fitId.set(out);
    setMsg(c.saved);
    onSaved();
  };

  return (
    <div className="mx-auto max-w-3xl pb-12 pt-10">
      <h1 className="font-display text-4xl md:text-5xl">📏 {c.title}</h1>
      <p className="mt-3 max-w-2xl text-lg text-ink-soft">{c.intro}</p>
      <p className="mt-2 text-sm text-ink-muted">🔒 {c.privacy}</p>

      <form onSubmit={save} noValidate className="mt-8 space-y-8">
        <div className="grid gap-4 sm:grid-cols-2">
          {FIELDS.map((f) => (
            <label key={f.key} className="flex flex-col gap-1.5">
              <span className="text-sm font-medium">{c[f.label]}</span>
              <input
                id={`fit-${f.key}`}
                inputMode="decimal"
                value={values[f.key]}
                onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
                className={`field !text-base ${bad.has(f.key) ? "!border-sale ring-2 ring-sale/15" : ""}`}
                dir="ltr"
                placeholder={`${f.min}–${f.max}`}
              />
              <span className="text-xs text-ink-muted">{c[`${f.label}Hint` as keyof typeof c] as string}</span>
            </label>
          ))}
        </div>

        <fieldset className="space-y-3">
          <legend className="text-sm font-medium">{c.fitPref}</legend>
          <div className="flex flex-wrap gap-2">
            {(["slim", "regular", "loose"] as const).map((p) => (
              <button key={p} type="button" aria-pressed={pref === p} onClick={() => setPref(p)} className="chip min-h-11 px-5">
                {c[p]}
              </button>
            ))}
          </div>
        </fieldset>

        <fieldset className="space-y-3">
          <legend className="text-sm font-medium">{c.gender}</legend>
          <div className="flex flex-wrap gap-2">
            {(["men", "women"] as const).map((g) => (
              <button key={g} type="button" aria-pressed={gender === g} onClick={() => setGender(gender === g ? undefined : g)} className="chip min-h-11 px-5">
                {c[g]}
              </button>
            ))}
          </div>
        </fieldset>

        {msg && <p role="status" className="rounded-xl bg-surface px-4 py-3 text-sm">{msg}</p>}
        <div className="flex flex-wrap gap-3">
          <button type="submit" className="btn btn-primary !min-h-12 px-8 text-base">{c.save}</button>
          {saved && (
            <button
              type="button"
              className="btn btn-ghost !min-h-12"
              onClick={() => {
                fitId.set(null);
                setMsg(null);
              }}
            >
              {c.clear}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
