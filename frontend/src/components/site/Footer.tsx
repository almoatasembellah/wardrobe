import Link from "next/link";

import { t, type Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

import { SplitLines } from "./Kit";
import { LogoMark } from "./Marks";
import { RequestButton } from "./RequestModal";
import { PHOTO_CREDITS } from "@/lib/editorialPhotos";

function FLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className="hs-root inline-flex">
      <span className="hs-nudge">{children}</span>
    </Link>
  );
}

export function Footer({ locale }: { locale: Locale }) {
  const c = site(locale);
  const d = t(locale);
  const year = new Date().getFullYear();
  const title = "text-xs uppercase tracking-[0.025em] text-white/60";

  return (
    <footer className="on-dark relative mt-20 overflow-hidden rounded-t-[2rem] bg-[#0a0a0a] text-white lg:mt-28">
      <div className="shell relative z-10 pb-10 pt-20 lg:pt-24">
        <div className="flex flex-col gap-8 border-b border-white/10 pb-16 lg:flex-row lg:items-end lg:justify-between">
          <SplitLines
            lines={[c.footer.cta]}
            stagger={100}
            className="max-w-[16ch] text-4xl font-semibold tracking-[-0.02em] sm:text-5xl md:text-6xl"
          />
          <RequestButton topic="brand_listing" variant="light" arrow="up-right">
            {c.listBrand}
          </RequestButton>
        </div>

        <div className="grid gap-12 py-16 md:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-4">
            <p className="flex items-center gap-2 text-lg font-semibold">
              <LogoMark className="text-xl text-[#cf8047]" /> Wardrobe
            </p>
            <p className="max-w-xs text-sm leading-relaxed text-white/55">{d.footer.about}</p>
          </div>
          <div className="space-y-4">
            <p className={title}>{c.footer.shop}</p>
            <ul className="space-y-3 text-sm">
              <li><FLink href={`/${locale}/products`}>{c.nav.products}</FLink></li>
              <li><FLink href={`/${locale}/brands`}>{c.nav.brands}</FLink></li>
              <li><FLink href={`/${locale}/search/image`}>{c.nav.photo}</FLink></li>
            </ul>
          </div>
          <div className="space-y-4">
            <p className={title}>{c.footer.brand}</p>
            <ul className="space-y-3 text-sm">
              <li><FLink href={`/${locale}#about`}>{c.nav.about}</FLink></li>
              <li>
                <RequestButton topic="other" className="hs-root inline-flex">
                  <span className="hs-nudge">{c.nav.contact}</span>
                </RequestButton>
              </li>
              <li><FLink href={`/${locale}/for-brands`}>{c.footer.forBrands}</FLink></li>
              <li>
                <RequestButton topic="correction" className="hs-root inline-flex">
                  <span className="hs-nudge">{c.footer.corrections}</span>
                </RequestButton>
              </li>
            </ul>
          </div>
          <div className="space-y-4">
            <p className={title}>{c.footer.language}</p>
            <ul className="space-y-3 text-sm">
              <li><FLink href="/ar">العربية</FLink></li>
              <li><FLink href="/en">English</FLink></li>
            </ul>
          </div>
        </div>

        <div className="flex flex-col items-center justify-between gap-4 border-t border-white/10 pt-8 text-xs text-white/65 sm:flex-row">
          <p>{c.footer.rights(year)}</p>
          <p>
            Developed by Eng/{" "}
            <a
              href="https://www.linkedin.com/in/almutasim-bellah/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-white/75 underline-offset-4 hover:text-white hover:underline"
            >
              Al-Mutasim Bellah
            </a>
          </p>
          <p className="flex gap-6">
            <Link href={`/${locale}/privacy`} className="inline-flex min-h-11 items-center underline-offset-4 hover:text-white hover:underline">{d.footer.privacy}</Link>
            <Link href={`/${locale}/terms`} className="inline-flex min-h-11 items-center underline-offset-4 hover:text-white hover:underline">{d.footer.terms}</Link>
          </p>
        </div>
      </div>
      <p className="relative z-10 mx-auto max-w-6xl px-4 pb-4 text-center text-[11px] text-white/60" dir="ltr">
        Photos:{" "}
        {PHOTO_CREDITS.map((p, i) => (
          <span key={p.id}>
            {i > 0 && ", "}
            <a href={p.page} target="_blank" rel="noopener noreferrer" className="underline-offset-2 hover:text-white hover:underline">
              {p.by}
            </a>
          </span>
        ))}{" "}
        on Unsplash
      </p>
      <p
        aria-hidden
        className="pointer-events-none absolute inset-x-0 -bottom-6 z-0 select-none text-center text-[clamp(4rem,16vw,13rem)] font-bold leading-none text-white/5 max-sm:-bottom-2"
      >
        WARDROBE
      </p>
    </footer>
  );
}
