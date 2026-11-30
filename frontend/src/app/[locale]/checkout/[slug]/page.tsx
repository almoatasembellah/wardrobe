import { notFound } from "next/navigation";

import { CheckoutForm } from "@/components/site/CheckoutForm";
import { api } from "@/lib/api";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export async function generateMetadata({ params }: PageProps<"/[locale]/checkout/[slug]">) {
  const { locale } = await params;
  return { title: site(locale as Locale).checkout.title, robots: { index: false } };
}

export default async function CheckoutPage({ params }: PageProps<"/[locale]/checkout/[slug]">) {
  const { locale, slug } = await params;
  const info = await api.checkout(slug);
  if (!info) notFound();
  return <CheckoutForm locale={locale as Locale} info={info} />;
}
