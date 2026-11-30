import type { MetadataRoute } from "next";

const SITE = (process.env.DOLABA_SITE_URL ?? "http://localhost:3100").replace(/\/$/, "");

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        // Staff area, API and personal pages (cart, checkout, order results) aren't for search engines.
        disallow: ["/admin", "/api/", "/ar/cart", "/en/cart", "/ar/checkout", "/en/checkout"],
      },
    ],
    sitemap: `${SITE}/sitemap.xml`,
  };
}
