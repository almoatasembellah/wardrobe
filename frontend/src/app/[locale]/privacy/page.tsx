import { LegalArticle } from "@/components/site/LegalArticle";
import type { Locale } from "@/lib/i18n";
import { legal } from "@/lib/legalCopy";

export async function generateMetadata({ params }: PageProps<"/[locale]/privacy">) {
  const { locale } = await params;
  return { title: legal(locale as Locale, "privacy").title };
}

export default async function Page({ params }: PageProps<"/[locale]/privacy">) {
  const { locale } = await params;
  return <LegalArticle page={legal(locale as Locale, "privacy")} />;
}
