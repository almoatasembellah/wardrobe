/**
 * Editorial photos in the home page's About section: real photographs under the Unsplash License
 * (free for commercial use, no permission needed, attribution appreciated: see the footer
 * credit and README). Served from Unsplash's image CDN, resized per request.
 *
 * Replace these with Wardrobe's own shoot (or partner brands' campaign photos, with their
 * written permission) when available: change the id here, nothing else.
 */

export interface EditorialPhoto {
  id: string; // images.unsplash.com/<id>
  page: string; // the photo's page on Unsplash
  by: string; // photographer
}

export const PHOTOS = {
  aboutMain: {
    id: "photo-1762605135012-56a59a059e60",
    page: "https://unsplash.com/photos/woman-in-a-long-beige-coat-stands-on-stairs-2O2cXJemDmo",
    by: "Mina Rad",
  },
  aboutInset: {
    id: "photo-1619603364937-8d7af41ef206",
    page: "https://unsplash.com/photos/man-in-brown-coat-standing--au3XMzfhro",
    by: "Taras Chernus",
  },
} satisfies Record<string, EditorialPhoto>;

const BASE = "https://images.unsplash.com/";

export function photoSrc(p: EditorialPhoto, width: number, quality = 78): string {
  return `${BASE}${p.id}?w=${width}&q=${quality}&auto=format&fit=crop`;
}

export function photoSet(p: EditorialPhoto, widths: number[], quality = 78): string {
  return widths.map((w) => `${photoSrc(p, w, quality)} ${w}w`).join(", ");
}

export const PHOTO_CREDITS = [PHOTOS.aboutMain, PHOTOS.aboutInset];
