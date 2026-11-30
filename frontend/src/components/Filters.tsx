"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState, useTransition } from "react";

import type { Category } from "@/lib/api";
import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";

import { SlidersIcon } from "./Icons";

const GENDERS = ["men", "women", "kids", "unisex"] as const;
const COLORS = [
  ["black", "#000000"], ["white", "#FFFFFF"], ["grey", "#8C8C8C"], ["beige", "#D8C7A8"],
  ["brown", "#6B4226"], ["blue", "#2F6DB5"], ["green", "#2E7D4F"], ["red", "#C62828"],
  ["pink", "#E8A0B4"], ["purple", "#6A3D9A"], ["yellow", "#F2C230"],
] as const;
export const MATERIALS = [
  ["cotton", "Cotton", "قطن"], ["linen", "Linen", "كتان"], ["denim", "Denim", "جينز"],
  ["leather", "Leather", "جلد طبيعي"], ["faux_leather", "Faux Leather", "جلد صناعي"],
  ["polyester", "Polyester", "بوليستر"], ["wool", "Wool", "صوف"], ["silk", "Silk", "حرير"],
] as const;
const SORTS = ["featured", "relevance", "newest", "price_asc", "price_desc"] as const;

/** Updates the URL in place — the server re-renders results without a full page reload. */
export function Filters({ locale, categories }: { locale: Locale; categories: Category[] }) {
  const d = t(locale);
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [pending, startTransition] = useTransition();

  const update = (mutate: (p: URLSearchParams) => void) => {
    const next = new URLSearchParams(params.toString());
    mutate(next);
    next.delete("page");
    startTransition(() => router.replace(`${pathname}?${next.toString()}`, { scroll: false }));
  };
  const toggle = (key: string, value: string) =>
    update((p) => {
      const values = p.getAll(key);
      p.delete(key);
      const nextValues = values.includes(value) ? values.filter((v) => v !== value) : [...values, value];
      nextValues.forEach((v) => p.append(key, v));
    });
  const has = (key: string, value: string) => params.getAll(key).includes(value);
  const setValue = (key: string, value: string) =>
    update((p) => (value ? p.set(key, value) : p.delete(key)));

  const [open, setOpen] = useState(false);
  // Chips: the selected state is styled by .chip[aria-pressed=true] in globals.css.

  return (
    <aside
      className={`text-sm md:sticky md:top-24 md:max-h-[calc(100vh-7rem)] md:self-start md:overflow-y-auto md:pe-2 [scrollbar-width:thin] ${pending ? "is-pending" : ""}`}
      aria-busy={pending}
    >
      <button
        type="button"
        className="btn btn-ghost mb-4 w-full md:hidden"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <SlidersIcon /> {d.filtersToggle}
      </button>
      <div className={`space-y-8 ${open ? "block" : "hidden md:block"}`}>
      <div className="flex items-center justify-between">
        <h2 className="text-xs uppercase tracking-[0.2em] text-ink-muted">{d.filters.title}</h2>
        <button
          className="link-draw text-xs text-ink-muted"
          onClick={() => update((p) => [...p.keys()].filter((k) => k !== "q").forEach((k) => p.delete(k)))}
        >
          {d.filters.clear}
        </button>
      </div>

      <label className="block space-y-2">
        <span className="text-xs uppercase tracking-widest text-ink-muted">{d.filters.sort}</span>
        <select
          className="w-full rounded-full border border-line bg-card px-3 py-2"
          value={params.get("sort") ?? (params.get("q") ? "relevance" : "featured")}
          onChange={(e) => setValue("sort", e.target.value)}
        >
          {SORTS.map((s) => (
            <option key={s} value={s}>
              {d.sort[s]}
            </option>
          ))}
        </select>
      </label>

      <fieldset className="space-y-2">
        <legend className="mb-2 text-xs uppercase tracking-widest text-ink-muted">{d.filters.category}</legend>
        {categories.map((root) => (
          <div key={root.slug} className="space-y-1">
            <label className="flex items-center gap-2 font-medium">
              <input className="accent-ink" type="checkbox" checked={has("category", root.slug)} onChange={() => toggle("category", root.slug)} />
              {localized(locale, root.name_en, root.name_ar)}
            </label>
            <div className="space-y-1 ps-6">
              {root.children.map((c) => (
                <label key={c.slug} className="flex items-center gap-2 text-ink-muted">
                  <input className="accent-ink" type="checkbox" checked={has("category", c.slug)} onChange={() => toggle("category", c.slug)} />
                  {localized(locale, c.name_en, c.name_ar)}
                </label>
              ))}
            </div>
          </div>
        ))}
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-xs uppercase tracking-widest text-ink-muted">{d.filters.gender}</legend>
        <div className="flex flex-wrap gap-2">
          {GENDERS.map((g) => (
            <button key={g} className="chip" aria-pressed={has("gender", g)} onClick={() => toggle("gender", g)}>
              {d.gender[g]}
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-xs uppercase tracking-widest text-ink-muted">{d.filters.price}</legend>
        <form
          className="flex items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            update((p) => {
              for (const k of ["price_min", "price_max"]) {
                const v = String(f.get(k) ?? "").trim();
                if (v) p.set(k, v);
                else p.delete(k);
              }
            });
          }}
        >
          <input name="price_min" inputMode="numeric" placeholder={d.filters.min} defaultValue={params.get("price_min") ?? ""} aria-label={d.filters.min} className="w-full rounded-full border border-line bg-card px-3 py-1.5" />
          <input name="price_max" inputMode="numeric" placeholder={d.filters.max} defaultValue={params.get("price_max") ?? ""} aria-label={d.filters.max} className="w-full rounded-full border border-line bg-card px-3 py-1.5" />
          <button className="btn btn-primary !min-h-9 !px-3 !text-xs">{d.filters.apply}</button>
        </form>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-xs uppercase tracking-widest text-ink-muted">{d.filters.color}</legend>
        <div className="flex flex-wrap gap-2">
          {COLORS.map(([family, hex]) => (
            <button
              key={family}
              title={family}
              aria-label={family}
              aria-pressed={has("color", family)}
              onClick={() => toggle("color", family)}
              className={`size-7 rounded-full border transition-transform duration-200 hover:scale-110 ${has("color", family) ? "ring-2 ring-ink ring-offset-2 ring-offset-bg" : "border-line"}`}
              style={{ background: hex }}
            />
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-xs uppercase tracking-widest text-ink-muted">{d.filters.material}</legend>
        <div className="flex flex-wrap gap-2">
          {MATERIALS.map(([key, en, ar]) => (
            <button key={key} className="chip" aria-pressed={has("material", key)} onClick={() => toggle("material", key)}>
              {locale === "ar" ? ar : en}
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="mb-2 text-xs uppercase tracking-widest text-ink-muted">{d.filters.availability}</legend>
        <select
          aria-label={d.filters.availability}
          className="w-full rounded-full border border-line bg-card px-3 py-2"
          value={params.get("availability") ?? ""}
          onChange={(e) => setValue("availability", e.target.value)}
        >
          <option value="">—</option>
          {(["available", "unavailable", "unknown"] as const).map((a) => (
            <option key={a} value={a}>
              {d.availability[a]}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-2">
          <input className="accent-ink" type="checkbox" checked={params.get("discounted") === "true"} onChange={(e) => setValue("discounted", e.target.checked ? "true" : "")} />
          {d.filters.discounted}
        </label>
      </fieldset>
      </div>
    </aside>
  );
}
