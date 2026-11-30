import type { LegalPage } from "@/lib/legalCopy";

/** Plain, readable long-form page (Privacy, Terms). */
export function LegalArticle({ page }: { page: LegalPage }) {
  return (
    <article className="mx-auto max-w-3xl pb-20 pt-10">
      <h1 className="text-4xl font-semibold tracking-[-0.02em] md:text-5xl">{page.title}</h1>
      <p className="mt-4 text-lg leading-relaxed text-ink-soft">{page.intro}</p>
      <p className="mt-2 text-sm text-ink-muted">{page.updated}</p>
      <div className="mt-10 space-y-9">
        {page.sections.map((s) => (
          <section key={s.title}>
            <h2 className="text-xl font-semibold">{s.title}</h2>
            <div className="mt-3 space-y-3 text-[16px] leading-relaxed text-ink-soft">
              {s.body.map((p) => (
                <p key={p}>{p}</p>
              ))}
            </div>
          </section>
        ))}
      </div>
    </article>
  );
}
