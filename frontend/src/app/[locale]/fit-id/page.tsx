import { Suspense } from "react";

import { FitIdForm } from "@/components/site/FitIdForm";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";
import { shareMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/fit-id">) {
  const { locale } = await params;
  const title = site(locale as Locale).fit.title;
  return { title, ...shareMeta({ locale: locale as Locale, path: "/fit-id", title }) };
}

export default async function Page({ params }: PageProps<"/[locale]/fit-id">) {
  const { locale } = await params;
  return (
    <Suspense>
      <FitIdForm locale={locale as Locale} />
    </Suspense>
  );
}
