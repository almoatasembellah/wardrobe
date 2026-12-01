import { LegalArticle } from "@/components/site/LegalArticle";
import type { Locale } from "@/lib/i18n";
import { legal } from "@/lib/legalCopy";
import { shareMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/privacy">) {
  const { locale } = await params;
  const title = legal(locale as Locale, "privacy").title;
  return { title, ...shareMeta({ locale: locale as Locale, path: "/privacy", title }) };
}

export default async function Page({ params }: PageProps<"/[locale]/privacy">) {
  const { locale } = await params;
  return <LegalArticle page={legal(locale as Locale, "privacy")} />;
}
