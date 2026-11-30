"use client";

import Lenis from "lenis";
import { usePathname } from "next/navigation";
import { useEffect } from "react";

import { setLenis } from "@/lib/scroll";

const ready = () => document.documentElement.classList.contains("is-ready");

/**
 * Site-wide motion: Lenis smooth scroll, play-once reveals ([data-reveal], [data-split]),
 * gated on the intro loader for [data-gate], and scroll-driven count-ups ([data-count]).
 */
export function Motion() {
  const pathname = usePathname();

  useEffect(() => {
    // Tells the boot script's safety net that the app started.
    (window as unknown as { __dolabaMotion?: boolean }).__dolabaMotion = true;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const lenis = new Lenis({ smoothWheel: true });
    setLenis(lenis);
    let id = requestAnimationFrame(function raf(t) {
      lenis.raf(t);
      id = requestAnimationFrame(raf);
    });
    return () => {
      cancelAnimationFrame(id);
      lenis.destroy();
      setLenis(null);
    };
  }, []);

  useEffect(() => {
    const waiting = new Set<Element>();
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          if (e.target.hasAttribute("data-gate") && !ready()) waiting.add(e.target);
          else e.target.classList.add("is-in");
          io.unobserve(e.target);
        }
      },
      { rootMargin: "0px 0px -8% 0px" },
    );
    const scan = () => {
      document
        .querySelectorAll("[data-reveal]:not(.is-in), [data-split]:not(.is-in)")
        .forEach((el) => io.observe(el));
    };
    const onReady = () => {
      waiting.forEach((el) => el.classList.add("is-in"));
      waiting.clear();
      // Also anything gated that is already on screen, in case the observer hasn't fired yet.
      document.querySelectorAll("[data-gate]:not(.is-in)").forEach((el) => {
        if (el.getBoundingClientRect().top < window.innerHeight) el.classList.add("is-in");
      });
    };
    scan();
    window.addEventListener("dolaba:ready", onReady);
    const mo = new MutationObserver(scan);
    mo.observe(document.body, { childList: true, subtree: true });

    // Count-ups: 0 when the element's top meets the viewport bottom, 1 when centres meet.
    let last = 0;
    let frame = 0;
    const phone = window.matchMedia("(max-width: 1023px)");
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => {
      frame = 0;
      const vh = window.innerHeight;
      // Parallax (phones): each layer moves at scrollY × its factor while near the top.
      if (phone.matches && !calm.matches && window.scrollY < vh * 1.5) {
        document.querySelectorAll<HTMLElement>("[data-parallax]").forEach((el) => {
          el.style.setProperty("--py", `${(window.scrollY * Number(el.dataset.parallax)).toFixed(1)}px`);
        });
      }
      document.querySelectorAll<HTMLElement>("[data-count]").forEach((el) => {
        const r = el.getBoundingClientRect();
        const p = Math.min(1, Math.max(0, (vh - r.top) / (vh / 2 + r.height / 2)));
        el.textContent = Math.round(p * Number(el.dataset.count)).toLocaleString(el.dataset.locale || "en");
      });
    };
    const onScroll = () => {
      const now = performance.now();
      if (frame || now - last < 16) return;
      last = now;
      frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      io.disconnect();
      mo.disconnect();
      window.removeEventListener("dolaba:ready", onReady);
      window.removeEventListener("scroll", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [pathname]);

  return null;
}
