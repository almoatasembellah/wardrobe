import type { Metadata, Viewport } from "next";
import { Onest, Readex_Pro } from "next/font/google";
import { notFound } from "next/navigation";

import { Footer } from "@/components/site/Footer";
import { Header, NavMenu } from "@/components/site/Header";
import { Loader } from "@/components/site/Loader";
import { Motion } from "@/components/site/Motion";
import { RequestModal } from "@/components/site/RequestModal";
import { SiteMain } from "@/components/site/SiteMain";
import { dir, isLocale, locales, t } from "@/lib/i18n";
import { SITE_URL, shareMeta } from "@/lib/seo";
import { site } from "@/lib/siteCopy";

import "../globals.css";
import "../site.css";

// Onest for Latin text, Readex Pro (geometric, closest match) for Arabic.
const latin = Onest({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--font-latin", display: "swap" });
const arabic = Readex_Pro({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-arabic",
  display: "swap",
});

export const viewport: Viewport = { themeColor: "#0a0a0a" };

export function generateStaticParams() {
  return locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: LayoutProps<"/[locale]">): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return {
    title: { default: "Wardrobe", template: "%s · Wardrobe" },
    description: t(locale).tagline,
    alternates: { languages: { ar: "/ar", en: "/en" } },
    metadataBase: new URL(SITE_URL),
    ...shareMeta({ locale }),
  };
}

// Runs before first paint: marks JS on, and skips the intro on later visits in this session
// or when the visitor prefers reduced motion. Safety net: if the app hasn't started within 6s
// (JS blocked or failed), drop the intro and show the page as plain HTML.
const BOOT = `(function(){var h=document.documentElement;h.classList.add('js');try{if(sessionStorage.getItem('dolaba-intro')||matchMedia('(prefers-reduced-motion: reduce)').matches){h.classList.add('intro-done','is-ready')}}catch(e){h.classList.add('intro-done','is-ready')}setTimeout(function(){if(!window.__dolabaMotion){h.classList.remove('js');h.classList.add('intro-done','is-ready');h.style.removeProperty('overflow')}},6000)})();`;

export default async function LocaleLayout({ children, params }: LayoutProps<"/[locale]">) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const c = site(locale);

  return (
    // suppressHydrationWarning: the boot script and browser extensions add classes to <html>.
    <html lang={locale} dir={dir(locale)} className={`site ${latin.variable} ${arabic.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: BOOT }} />
      </head>
      <body className="min-h-screen">
        <Loader tagline={c.loaderTagline} loading={c.loading} />
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:start-4 focus:top-4 focus:z-[60] focus:rounded-[0.875rem] focus:bg-[#0a0a0a] focus:px-4 focus:py-2 focus:text-sm focus:text-white"
        >
          {t(locale).skipToContent}
        </a>
        <Header locale={locale} />
        <SiteMain locale={locale}>{children}</SiteMain>
        <Footer locale={locale} />
        <NavMenu locale={locale} />
        <RequestModal locale={locale} />
        <Motion />
      </body>
    </html>
  );
}
