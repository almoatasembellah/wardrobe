import type { Metadata } from "next";

import { ImageSearch } from "@/components/ImageSearch";
import { t, type Locale } from "@/lib/i18n";

export async function generateMetadata({ params }: PageProps<"/[locale]/search/image">): Promise<Metadata> {
  return { title: t((await params).locale as Locale).imageSearch.title };
}

export default async function ImageSearchPage({ params }: PageProps<"/[locale]/search/image">) {
  const locale = (await params).locale as Locale;
  return (
    <div className="pt-12">
      <ImageSearch locale={locale} />
    </div>
  );
}
