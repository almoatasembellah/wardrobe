"use client";

import { useRef, useState, ViewTransition } from "react";

import { imgSrc } from "@/lib/api";

/* eslint-disable @next/next/no-img-element -- retailer images */

/**
 * Desktop: main photo with thumbnails; switching crossfades and the photo zooms on hover.
 * Phones: swipe between photos with dots; the first photo morphs in from the card you tapped.
 */
export function Gallery({ images, alt, label, morphName }: { images: string[]; alt: string; label: string; morphName?: string }) {
  const [active, setActive] = useState(0);
  const [swiped, setSwiped] = useState(0);
  const strip = useRef<HTMLDivElement>(null);
  const srcs = images.map((u) => imgSrc(u, 1200)).filter((u): u is string => !!u);
  const thumbs = images.map((u) => imgSrc(u, 200)).filter((u): u is string => !!u);

  if (srcs.length === 0) {
    return (
      <div className="flex aspect-[4/5] items-center justify-center rounded-[var(--radius-l)] bg-surface font-display text-8xl text-ink-muted/25">
        {label.slice(0, 1).toUpperCase()}
      </div>
    );
  }

  const first = <img src={srcs[0]} alt={alt} className="aspect-[4/5] w-full object-cover" />;

  return (
    <>
      {/* phones & tablets */}
      <div className="lg:hidden">
        <div
          ref={strip}
          className="swipe rounded-[var(--radius-l)] bg-surface ring-1 ring-line"
          tabIndex={0}
          role="region"
          aria-label={alt}
          onScroll={(e) => {
            const el = e.currentTarget;
            setSwiped(Math.round(Math.abs(el.scrollLeft) / el.clientWidth));
          }}
        >
          <div>{morphName ? <ViewTransition name={morphName} share="morph" default="none">{first}</ViewTransition> : first}</div>
          {srcs.slice(1).map((src, i) => (
            <div key={src}>
              <img src={src} alt={`${alt} ${i + 2}`} loading="lazy" className="aspect-[4/5] w-full object-cover" />
            </div>
          ))}
        </div>
        {srcs.length > 1 && (
          <div className="mt-3 flex justify-center gap-1.5" role="tablist" aria-label={alt}>
            {srcs.map((src, i) => (
              <button
                key={src}
                type="button"
                role="tab"
                aria-selected={i === swiped}
                aria-label={`${alt} ${i + 1}`}
                onClick={() => {
                  const el = strip.current!;
                  const dir = getComputedStyle(el).direction === "rtl" ? -1 : 1;
                  el.scrollTo({ left: dir * i * el.clientWidth, behavior: "smooth" });
                }}
                className="grid h-11 min-w-7 place-items-center px-1"
              >
                <span className={`block h-1.5 rounded-full transition-all duration-300 ${i === swiped ? "w-5 bg-ink" : "w-1.5 bg-ink/25"}`} />
              </button>
            ))}
          </div>
        )}
      </div>

      {/* desktop */}
      <div className="hidden flex-col-reverse gap-3 lg:flex lg:flex-row">
        {srcs.length > 1 && (
          <div className="flex gap-2 overflow-x-auto lg:w-20 lg:flex-col" role="tablist" aria-label={alt}>
            {srcs.map((src, i) => (
              <button
                key={src}
                type="button"
                role="tab"
                aria-selected={i === active}
                aria-label={`${alt} ${i + 1}`}
                onClick={() => setActive(i)}
                onMouseEnter={() => setActive(i)}
                className={`shrink-0 overflow-hidden rounded-[var(--radius-s)] border-2 transition-[border-color,opacity] duration-300 ${
                  i === active ? "border-ink" : "border-transparent opacity-60 hover:opacity-100"
                }`}
              >
                <img src={thumbs[i] ?? src} alt="" loading="lazy" className="aspect-[3/4] w-16 object-cover lg:w-full" />
              </button>
            ))}
          </div>
        )}
        <div className="zoom-frame relative min-w-0 flex-1 rounded-[var(--radius-l)] bg-surface ring-1 ring-line">
          <img key={srcs[active]} src={srcs[active]} alt={alt} className="fade-in aspect-[4/5] w-full object-cover" />
        </div>
      </div>
    </>
  );
}
