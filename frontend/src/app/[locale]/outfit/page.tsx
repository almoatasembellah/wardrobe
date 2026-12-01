import { Suspense } from "react";

import { OutfitBuilder } from "@/components/site/OutfitBuilder";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";
import { shareMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/outfit">) {
  const { locale } = await params;
  const title = site(locale as Locale).outfit.title;
  return { title, ...shareMeta({ locale: locale as Locale, path: "/outfit", title }) };
}

export default async function Page({ params }: PageProps<"/[locale]/outfit">) {
  const { locale } = await params;
  return (
    <Suspense>
      <OutfitBuilder locale={locale as Locale} />
    </Suspense>
  );
}
