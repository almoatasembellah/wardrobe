"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { t, type Locale } from "@/lib/i18n";

import { ArrowIcon, SearchIcon } from "./Icons";

export function SearchBox({ locale, large = false }: { locale: Locale; large?: boolean }) {
  const router = useRouter();
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const d = t(locale);

  return (
    <form
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        const query = q.trim();
        router.push(`/${locale}/products${query ? `?q=${encodeURIComponent(query)}` : ""}`);
      }}
      className={`group flex w-full min-w-0 items-center gap-2 rounded-full border border-line bg-card transition-[border-color,box-shadow] duration-300 focus-within:border-ink focus-within:shadow-[0_8px_30px_-16px_rgb(20_19_17/0.45)] hover:border-ink/40 ${
        large ? "h-14 ps-5 pe-2 text-base" : "h-12 ps-4 pe-0.5 text-sm"
      }`}
    >
      <SearchIcon className={`shrink-0 text-ink-muted ${large ? "size-5" : "size-4"}`} />
      <input
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={d.searchPlaceholder}
        aria-label={d.search}
        className="min-h-11 w-0 min-w-0 flex-1 self-stretch bg-transparent outline-none placeholder:text-ink-muted [&::-webkit-search-cancel-button]:hidden"
      />
      <button
        type="submit"
        aria-label={d.search}
        className={`btn btn-primary shrink-0 ${large ? "!min-h-11 !px-5" : "!min-h-11 !min-w-11 !px-3 !text-xs"}`}
      >
        {large ? (
          <>
            {d.search} <ArrowIcon />
          </>
        ) : (
          <ArrowIcon className="size-3.5" />
        )}
      </button>
    </form>
  );
}
