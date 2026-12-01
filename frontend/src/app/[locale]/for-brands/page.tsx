import { BrandSignupForm } from "@/components/site/BrandSignupForm";
import type { Locale } from "@/lib/i18n";
import { forBrands } from "@/lib/legalCopy";
import { shareMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/for-brands">) {
  const { locale } = await params;
  const c = forBrands(locale as Locale);
  return { title: c.title, description: c.intro, ...shareMeta({ locale: locale as Locale, path: "/for-brands", title: c.title, description: c.intro }) };
}

function List({ title, items, numbered = false }: { title: string; items: string[]; numbered?: boolean }) {
  const Tag = numbered ? "ol" : "ul";
  return (
    <section className="rounded-[var(--radius-l)] bg-card p-6 ring-1 ring-line sm:p-8">
      <h2 className="text-2xl font-semibold">{title}</h2>
      <Tag className="mt-5 space-y-4 text-[16px] leading-relaxed text-ink-soft">
        {items.map((it, i) => (
          <li key={it} className="flex gap-3">
            <span aria-hidden className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-full bg-ink text-sm font-semibold text-bg">
              {numbered ? i + 1 : "✓"}
            </span>
            <span className="min-w-0">{it}</span>
          </li>
        ))}
      </Tag>
    </section>
  );
}

export default async function Page({ params }: PageProps<"/[locale]/for-brands">) {
  const { locale } = await params;
  const c = forBrands(locale as Locale);
  return (
    <div className="mx-auto max-w-5xl pb-20 pt-10">
      <header className="max-w-3xl">
        <h1 className="text-4xl font-semibold tracking-[-0.02em] md:text-6xl">{c.title}</h1>
        <p className="mt-5 text-lg leading-relaxed text-ink-soft md:text-xl">{c.intro}</p>
      </header>
      <div className="mt-12 grid gap-6 md:grid-cols-2">
        <List title={c.free.title} items={c.free.items} />
        <List title={c.paid.title} items={c.paid.items} />
      </div>
      <div className="mt-6">
        <List title={c.steps.title} items={c.steps.items} numbered />
      </div>
      <div id="join" className="mt-12 scroll-mt-28">
        <BrandSignupForm locale={locale as Locale} />
      </div>
    </div>
  );
}
