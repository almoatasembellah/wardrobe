"use client";

import Link from "next/link";
import { useState } from "react";

import { imgSrc } from "@/lib/api";

import { ArrowRight, LogoMark } from "./Marks";

/* eslint-disable @next/next/no-img-element -- retailer images */

export type HeroItem = { href: string; caption: string; title: string; image: string | null };

/** Small glass card cycling through the newest products. */
export function HeroCard({ items, prev, next }: { items: HeroItem[]; prev: string; next: string }) {
  const [i, setI] = useState(0);
  const [dir, setDir] = useState(1);
  const n = items.length;
  if (n === 0) return null;
  const step = (s: number) => {
    setDir(s);
    setI((v) => (v + s + n) % n);
  };
  const current = items[i];

  return (
    <div className="w-full max-w-sm rounded-[1.25rem] bg-white/70 p-2 shadow-sm ring-1 ring-[rgb(230_229_226/0.7)] backdrop-blur-md lg:w-[19rem]">
      <div className="flex gap-2 rounded-[0.875rem]">
        <button
          type="button"
          onClick={() => step(1)}
          aria-label={next}
          className="relative grid aspect-square w-24 shrink-0 place-items-center overflow-hidden rounded-[0.875rem] bg-[#0a0a0a] text-3xl text-white"
        >
          {current.image ? (
            <img key={current.image} src={imgSrc(current.image, 400)!} alt="" className="fade-in absolute inset-0 size-full object-cover" />
          ) : (
            <LogoMark className="text-[#cf8047]" />
          )}
        </button>
        <div className="flex min-w-0 flex-1 flex-col justify-between rounded-[0.875rem] bg-[rgb(241_240_238/0.7)] p-3">
          <div className="relative min-h-[3.25rem]">
            {items.map((it, k) => (
              <Link
                key={it.href}
                href={it.href}
                tabIndex={k === i ? 0 : -1}
                aria-hidden={k !== i}
                data-state={k === i ? "in" : (k - i) * dir < 0 ? "before" : "after"}
                className="hc-item block"
              >
                <span className="block truncate text-[0.65rem] font-medium uppercase tracking-[0.05em] text-[rgb(17_17_17/0.45)]">
                  {it.caption}
                </span>
                <span className="line-clamp-2 text-sm font-medium leading-[1.35]">{it.title}</span>
              </Link>
            ))}
          </div>
          <div className="mt-2 flex items-center justify-between">
            <span className="flex gap-1">
              {items.map((it, k) => (
                <span
                  key={it.href}
                  className={`h-1 rounded-full transition-all duration-300 ${k === i ? "w-4 bg-[rgb(17_17_17/0.7)]" : "w-1.5 bg-[rgb(17_17_17/0.2)]"}`}
                />
              ))}
            </span>
            <span className="flex gap-1.5">
              <button
                type="button"
                onClick={() => step(-1)}
                aria-label={prev}
                className="grid size-7 place-items-center rounded-full bg-white text-[rgb(17_17_17/0.7)] ring-1 ring-[#e6e5e2] hover:text-[#111]"
              >
                <ArrowRight className="rotate-180 rtl:rotate-0" />
              </button>
              <button
                type="button"
                onClick={() => step(1)}
                aria-label={next}
                className="grid size-7 place-items-center rounded-full bg-white text-[rgb(17_17_17/0.7)] ring-1 ring-[#e6e5e2] hover:text-[#111]"
              >
                <ArrowRight className="rtl:rotate-180" />
              </button>
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
