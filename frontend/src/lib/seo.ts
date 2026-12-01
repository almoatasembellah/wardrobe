import { statSync } from "node:fs";
import { join } from "node:path";

import type { Metadata } from "next";

import { t, type Locale } from "@/lib/i18n";

/**
 * Link previews (WhatsApp, Facebook, LinkedIn, X). Crawlers don't run JavaScript, so these tags
 * are rendered on the server through Next's metadata API and must carry absolute URLs:
 * DOLABA_SITE_URL is the public https address of the live site.
 */
export const SITE_URL = (process.env.DOLABA_SITE_URL ?? "http://localhost:3100").replace(/\/$/, "");

export const siteName = (locale: Locale) => (locale === "ar" ? "دولاب" : "Wardrobe");
const ogLocale = (locale: Locale) => (locale === "ar" ? "ar_EG" : "en_US");

/** The branded 1200×630 card in public/og. ?v=<mtime> makes WhatsApp drop its cached copy after a change. */
const SHARE_IMAGE = "/og/wardrobe-share.jpg";
function shareImageUrl(): string {
  try {
    const mtime = Math.floor(statSync(join(process.cwd(), "public", SHARE_IMAGE)).mtimeMs / 1000);
    return `${SHARE_IMAGE}?v=${mtime}`;
  } catch {
    return SHARE_IMAGE;
  }
}

type ShareOptions = {
  locale: Locale;
  /** Path after the locale, e.g. "/products" or "" for the home page. */
  path?: string;
  title?: string;
  description?: string;
  /** A detail page's own main photo (absolute URL or a path on this site). Falls back to the branded card. */
  image?: string | null;
  imageAlt?: string;
};

/** openGraph + twitter metadata for one page. Pages that set their own title should spread this in too. */
export function shareMeta({ locale, path = "", title, description, image, imageAlt }: ShareOptions): Metadata {
  const name = siteName(locale);
  const ogTitle = title ? `${title} · ${name}` : name;
  const desc = description || t(locale).tagline;
  const images = image
    ? [{ url: image, alt: imageAlt ?? ogTitle }]
    : [
        {
          url: shareImageUrl(),
          width: 1200,
          height: 630,
          type: "image/jpeg",
          alt: locale === "ar" ? "دولاب — كل البراندات المصرية في بحث واحد" : "Wardrobe — every Egyptian brand, one search",
        },
      ];
  return {
    openGraph: {
      type: "website",
      siteName: name,
      locale: ogLocale(locale),
      alternateLocale: ogLocale(locale === "ar" ? "en" : "ar"),
      url: `/${locale}${path}`,
      title: ogTitle,
      description: desc,
      images,
    },
    twitter: { card: "summary_large_image", title: ogTitle, description: desc, images: images.map((i) => i.url) },
  };
}
