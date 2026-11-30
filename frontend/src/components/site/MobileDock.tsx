"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";

import { t, type Locale } from "@/lib/i18n";

import { CameraIcon } from "../Icons";
import { SearchBox } from "../SearchBox";

/**
 * Phones: a floating search bar that rises once you scroll past the hero, so search stays
 * under your thumb. It tucks away again over the footer.
 */
export function MobileDock({ locale }: { locale: Locale }) {
  const [shown, setShown] = useState(false);
  const d = t(locale);

  useEffect(() => {
    let pastHero = false;
    let overFooter = false;
    let focused = false;
    const apply = () => setShown(focused || (pastHero && !overFooter));
    const onScroll = () => {
      const hero = document.getElementById("home");
      pastHero = window.scrollY > (hero ? hero.offsetHeight - window.innerHeight * 0.35 : 600);
      apply();
    };
    const footer = document.querySelector("footer");
    const io = new IntersectionObserver(([e]) => {
      overFooter = e.isIntersecting;
      apply();
    });
    if (footer) io.observe(footer);
    const dock = document.getElementById("mobile-dock");
    const onFocus = () => {
      focused = true;
      apply();
    };
    const onBlur = () => {
      focused = false;
      apply();
    };
    dock?.addEventListener("focusin", onFocus);
    dock?.addEventListener("focusout", onBlur);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      io.disconnect();
      window.removeEventListener("scroll", onScroll);
      dock?.removeEventListener("focusin", onFocus);
      dock?.removeEventListener("focusout", onBlur);
    };
  }, []);

  return (
    <div
      id="mobile-dock"
      aria-hidden={!shown}
      inert={!shown}
      className={`dock fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-40 lg:hidden ${shown ? "is-shown" : ""}`}
    >
      <div className="flex items-center gap-2 rounded-full border border-white/60 bg-white/80 p-1.5 shadow-[0_18px_40px_-16px_rgb(17_17_17/0.45)] backdrop-blur-xl">
        <div className="min-w-0 flex-1">
          <Suspense>
            <SearchBox locale={locale} />
          </Suspense>
        </div>
        <Link
          href={`/${locale}/search/image`}
          aria-label={d.imageSearch.entry}
          className="photo-cta grid size-12 shrink-0 place-items-center rounded-full"
        >
          <CameraIcon className="size-5" />
        </Link>
      </div>
    </div>
  );
}
