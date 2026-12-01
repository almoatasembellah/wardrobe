import type { Metadata } from "next";

import { ImageSearch } from "@/components/ImageSearch";
import { t, type Locale } from "@/lib/i18n";
import { shareMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/search/image">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const title = t(locale).imageSearch.title;
  return { title, ...shareMeta({ locale, path: "/search/image", title }) };
}

export default async function ImageSearchPage({ params }: PageProps<"/[locale]/search/image">) {
  const locale = (await params).locale as Locale;
  return (
    <div className="pt-12">
      <ImageSearch locale={locale} />
    </div>
  );
}
