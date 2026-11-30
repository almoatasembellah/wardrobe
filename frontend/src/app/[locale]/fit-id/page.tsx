import { Suspense } from "react";

import { FitIdForm } from "@/components/site/FitIdForm";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export async function generateMetadata({ params }: PageProps<"/[locale]/fit-id">) {
  const { locale } = await params;
  return { title: site(locale as Locale).fit.title };
}

export default async function Page({ params }: PageProps<"/[locale]/fit-id">) {
  const { locale } = await params;
  return (
    <Suspense>
      <FitIdForm locale={locale as Locale} />
    </Suspense>
  );
}
