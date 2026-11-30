"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import type { Locale } from "@/lib/i18n";
import { openMenu, openRequest, scrollToId, startScroll, stopScroll } from "@/lib/scroll";
import { site } from "@/lib/siteCopy";

import { CameraIcon } from "../Icons";
import { LanguageSwitch } from "../LanguageSwitch";
import { CartButton } from "./CartButton";
import { SearchBox } from "../SearchBox";
import { LogoMark, MenuIcon, XIcon } from "./Marks";

type Item = { key: string; label: string; href?: string; anchor?: string; contact?: boolean };

function useItems(locale: Locale): Item[] {
  const c = site(locale).nav;
  return [
    { key: "home", label: c.home, href: `/${locale}`, anchor: "home" },
    { key: "products", label: c.products, href: `/${locale}/products` },
    { key: "brands", label: c.brands, href: `/${locale}/brands` },
    { key: "photo", label: c.photo, href: `/${locale}/search/image` },
    { key: "about", label: c.about, href: `/${locale}#about`, anchor: "about" },
    { key: "contact", label: c.contact, contact: true },
  ];
}

/** Click routing shared by the header and the menu: anchors scroll on the home page. */
function useGo(locale: Locale) {
  const router = useRouter();
  const pathname = usePathname();
  return useCallback(
    (item: Item) => {
      if (item.contact) return openRequest("other");
      const onHome = pathname === `/${locale}`;
      if (onHome && item.anchor && scrollToId(item.anchor)) return;
      if (item.href) router.push(item.href);
    },
    [locale, pathname, router],
  );
}

export function Wordmark({ locale, onClick }: { locale: Locale; onClick?: (e: React.MouseEvent) => void }) {
  return (
    <Link href={`/${locale}`} onClick={onClick} className="inline-flex min-h-11 shrink-0 items-center">
      <span className="hs flex items-center gap-2 text-lg font-semibold tracking-[-0.01em]">
        <LogoMark className="text-xl text-[var(--accent)]" />
        Wardrobe
        <span className="text-sm font-normal text-ink-muted" lang="ar">
          دولاب
        </span>
      </span>
    </Link>
  );
}

export function Header({ locale }: { locale: Locale }) {
  const pathname = usePathname();
  const isHome = pathname === `/${locale}`;
  const items = useItems(locale);
  const go = useGo(locale);
  const c = site(locale);
  const [compact, setCompact] = useState(false);

  // Phones: the header stays on screen and turns compact glass once you scroll.
  useEffect(() => {
    const onScroll = () => setCompact(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      data-reveal="up"
      data-gate=""
      data-compact={compact ? "" : undefined}
      style={{ "--d": "150ms", "--from": "translateY(-14px)" } as React.CSSProperties}
      className={`inset-x-0 top-0 z-50 ${isHome ? "absolute max-lg:fixed" : "relative border-b border-line bg-bg max-lg:sticky"}`}
    >
      <div className="header-bar">
      <div className="header-row shell flex items-center justify-between gap-6 py-5 sm:py-6">
        <Wordmark
          locale={locale}
          onClick={(e) => {
            if (isHome && scrollToId("home")) e.preventDefault();
          }}
        />

        <nav className="hidden lg:block" aria-label="Wardrobe">
          <ul className="flex gap-8 text-sm font-medium">
            {items
              .filter((i) => i.key !== "photo" && (isHome ? true : i.key !== "home" && i.key !== "about"))
              .map((i) => {
                const current = i.href && !i.anchor ? pathname.startsWith(i.href) : isHome && i.key === "home";
                return (
                  <li key={i.key}>
                    <button
                      type="button"
                      onClick={() => go(i)}
                      aria-current={current ? "page" : undefined}
                      className="hs-root"
                    >
                      <span className={`hs-lift inline-block ${current ? "!opacity-100" : ""}`}>{i.label}</span>
                    </button>
                  </li>
                );
              })}
          </ul>
        </nav>

        {!isHome && (
          <div className="hidden min-w-0 max-w-xs flex-1 xl:block">
            <Suspense>
              <SearchBox locale={locale} />
            </Suspense>
          </div>
        )}

        <div className="flex items-center gap-2 sm:gap-3">
          {/* The core action, always one tap away. */}
          <Link
            href={`/${locale}/search/image`}
            aria-label={c.nav.photo}
            className="photo-cta inline-flex min-h-10 items-center gap-2 rounded-[0.875rem] px-3 text-xs font-semibold sm:px-4"
          >
            <CameraIcon className="size-4" />
            <span className="hidden sm:inline">{c.nav.photo}</span>
          </Link>
          <CartButton locale={locale} />
          <span className="glass px-3 py-2 text-xs font-medium max-sm:hidden">
            <LanguageSwitch locale={locale} />
          </span>
          <button type="button" onClick={openMenu} className="glass" aria-label={c.menu}>
            <span className="hs flex min-h-11 items-center gap-2 px-4 py-2 text-xs font-medium uppercase tracking-[0.05em] sm:min-h-0">
              <MenuIcon className="text-sm" />
              <span className="hidden sm:inline">{c.menu}</span>
            </span>
          </button>
        </div>
      </div>

      {!isHome && (
        <div className="shell flex items-center gap-2 pb-4 xl:hidden">
          <div className="min-w-0 flex-1">
            <Suspense>
              <SearchBox locale={locale} />
            </Suspense>
          </div>
        </div>
      )}
      </div>
    </header>
  );
}

/** Full-screen dark menu, opened by the header's Menu button. */
export function NavMenu({ locale }: { locale: Locale }) {
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);
  const items = useItems(locale);
  const go = useGo(locale);
  const c = site(locale);

  const close = useCallback(() => {
    setOpen(false);
    setTimeout(() => setMounted(false), 500);
  }, []);

  useEffect(() => {
    const onOpen = () => {
      setMounted(true);
      setTimeout(() => setOpen(true), 20);
    };
    window.addEventListener("dolaba:menu", onOpen);
    return () => window.removeEventListener("dolaba:menu", onOpen);
  }, []);

  useEffect(() => {
    if (!open) return;
    stopScroll();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      startScroll();
    };
  }, [open, close]);

  if (!mounted) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={c.menu}
      data-lenis-prevent
      className={`overlay-fade fixed inset-0 z-[115] flex flex-col overflow-y-auto bg-[#0a0a0a] text-white ${open ? "is-open" : ""}`}
    >
      <div className="shell flex items-center justify-between py-5 sm:py-6">
        <span className="flex items-center gap-2 text-lg font-semibold">
          <LogoMark className="text-xl text-[#cf8047]" /> Wardrobe
        </span>
        <button
          type="button"
          onClick={close}
          autoFocus
          className="inline-flex items-center gap-2 rounded-[0.875rem] border border-white/15 px-4 py-2 text-xs font-medium uppercase tracking-[0.05em] text-white/70 transition-colors hover:border-white/40 hover:text-white"
        >
          <XIcon className="text-sm" /> {c.close}
        </button>
      </div>

      <nav className="shell flex flex-1 flex-col justify-center py-6" aria-label={c.menu}>
        <ul className="flex flex-col gap-1">
          {items.map((item, i) => (
            <li key={item.key}>
              <button
                type="button"
                onClick={() => {
                  close();
                  setTimeout(() => go(item), item.contact ? 250 : 0);
                }}
                className="menu-item group flex w-full items-baseline gap-4 py-2 text-start text-4xl font-semibold tracking-[-0.02em] sm:text-6xl"
                style={{ transitionDelay: `${i * 45 + 80}ms` }}
              >
                <span className="text-base font-normal text-white/30 transition-colors duration-300 group-hover:text-[#cf8047]" dir="ltr">
                  0{i + 1}
                </span>
                <span className="text-white/70 transition-colors duration-300 group-hover:text-white">{item.label}</span>
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="shell flex justify-end border-t border-white/10 py-6 text-xs uppercase tracking-[0.025em] text-white/45">
        <button
          type="button"
          onClick={() => {
            close();
            setTimeout(() => openRequest("brand_listing"), 250);
          }}
          className="w-fit text-white/70 hover:text-white hover:underline"
        >
          {c.listBrand} <span className="inline-block rtl:-scale-x-100">→</span>
        </button>
      </div>
    </div>
  );
}
