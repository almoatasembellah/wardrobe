"use client";

import { useEffect, useState } from "react";

import { startScroll, stopScroll } from "@/lib/scroll";

import { LogoMark } from "./Marks";

const FILL_MS = 1300;
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

/**
 * Full-screen intro that counts 000 → 100 and slides up, once per browser session.
 * The inline head script marks html.intro-done on later visits, so it never paints then.
 */
export function Loader({ tagline, loading }: { tagline: string; loading: string }) {
  const [progress, setProgress] = useState(0);
  const [leaving, setLeaving] = useState(false);
  const [gone, setGone] = useState(false);

  useEffect(() => {
    // Later visits: html.intro-done already hides the panel (CSS); nothing to run.
    if (document.documentElement.classList.contains("intro-done")) return;
    stopScroll();
    let done = false;
    const start = performance.now();
    let leaveTimer = 0;
    // A timer (not rAF) so the intro still completes in a background tab.
    const id = window.setInterval(() => {
      const t = Math.min(1, (performance.now() - start) / FILL_MS);
      setProgress(Math.round(ease(t) * 100));
      if (t < 1) return;
      clearInterval(id);
      setLeaving(true);
      // The slide-up lasts 0.75s; finish on a timer so a missed transitionend can't trap scroll.
      leaveTimer = window.setTimeout(() => {
        done = true;
        document.documentElement.classList.add("intro-done", "is-ready");
        try {
          sessionStorage.setItem("dolaba-intro", "1");
        } catch {
          /* private mode: the intro plays again next time */
        }
        startScroll();
        window.dispatchEvent(new Event("dolaba:ready"));
        setGone(true);
      }, 780);
    }, 16);
    return () => {
      clearInterval(id);
      clearTimeout(leaveTimer);
      if (!done) startScroll(); // balance stopScroll (React dev runs effects twice)
    };
  }, []);

  if (gone) return null;
  return (
    <div
      className={`loader ${leaving ? "is-leaving" : ""}`}
      aria-hidden
    >
      <div className="loader-center flex flex-col items-center gap-5 text-center">
        <p className="flex items-center gap-2 text-2xl font-semibold sm:text-3xl">
          <LogoMark className="text-[1.875rem] text-[#cf8047]" /> Wardrobe
        </p>
        <p className="max-w-[24ch] text-sm text-white/55">{tagline}</p>
      </div>
      <div className="flex w-[min(22rem,72vw)] flex-col gap-3">
        <div className="h-px bg-white/15">
          <div className="h-full bg-[#cf8047] transition-[width] duration-100 ease-out" style={{ width: `${progress}%` }} />
        </div>
        <div className="flex justify-between text-xs font-medium uppercase tracking-[0.05em] text-white/45">
          <span>{loading}</span>
          <span className="tabular-nums text-white/80" dir="ltr">
            {String(progress).padStart(3, "0")}
          </span>
        </div>
      </div>
    </div>
  );
}
