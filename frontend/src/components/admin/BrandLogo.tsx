"use client";

/* eslint-disable @next/next/no-img-element -- brand logos from many hosts */

import Link from "next/link";
import { useState } from "react";

import { adminFetch, mediaSrc, type Brand } from "@/lib/adminApi";

import { Button, Card, ConfirmDialog, ErrorNote } from "./ui";

const IMAGE = /\.(png|jpe?g|webp|gif|svg|avif|ico)$/i;

interface Candidate {
  url: string;
  source: string;
}

/** Brand page card: the logo shown on the site, found on the brand's website or uploaded. */
export function BrandLogo({ brand, canEdit, onChanged }: { brand: Brand; canEdit: boolean; onChanged: (logo: string | null) => void }) {
  const [found, setFound] = useState<{ website: string; candidates: Candidate[] } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const [broken, setBroken] = useState<Set<string>>(new Set());

  const run = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  const find = () => run("find", async () => setFound(await adminFetch(`/brands/${brand.id}/logo/find`, { method: "POST" })));
  const use = (url: string) =>
    run(url, async () => {
      const r = await adminFetch<{ logo_url: string }>(`/brands/${brand.id}/logo/use`, { json: { url } });
      onChanged(r.logo_url);
      setFound(null);
    });
  const upload = (file: File) =>
    run("upload", async () => {
      const form = new FormData();
      form.append("file", file);
      const r = await adminFetch<{ logo_url: string }>(`/brands/${brand.id}/logo/upload`, { form });
      onChanged(r.logo_url);
      setFound(null);
    });

  return (
    <Card className="mb-8">
      <div className="flex flex-wrap items-start gap-5">
        <div className="grid size-28 shrink-0 place-items-center overflow-hidden rounded-2xl border border-line bg-[repeating-conic-gradient(#f1efec_0_25%,#fff_0_50%)] bg-[length:16px_16px] p-3">
          {brand.logo_url && IMAGE.test(new URL(brand.logo_url, "http://x").pathname) ? (
            <img src={mediaSrc(brand.logo_url)} alt={`${brand.name} logo`} className="max-h-full max-w-full object-contain" />
          ) : (
            <span className="text-4xl font-semibold text-ink-muted">{brand.name.slice(0, 1).toUpperCase()}</span>
          )}
        </div>
        <div className="min-w-0 flex-1 space-y-3">
          <div>
            <h2 className="text-lg font-semibold">Logo</h2>
            <p className="mt-1 max-w-2xl text-sm text-ink-muted">
              Shown on the brand&apos;s cards on the site. Find it on the brand&apos;s own website, or upload a PNG (a transparent background looks best).
              {!brand.logo_url && " Until there's a logo, the site shows the brand's first letter."}
            </p>
            {brand.logo_url && !IMAGE.test(new URL(brand.logo_url, "http://x").pathname) && (
              <p className="mt-2 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
                The saved logo link isn&apos;t a picture (it looks like a page link), so the site doesn&apos;t show it. Use <b>Find</b> or <b>Upload</b> to replace it.
              </p>
            )}
          </div>
          {canEdit && (
            <div className="flex flex-wrap items-center gap-2">
              <Button onClick={find} disabled={!!busy}>
                {busy === "find" ? "Looking on the website…" : "🔎 Find on the brand's website"}
              </Button>
              <label className={`inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-full border border-line bg-card px-4 text-sm font-medium hover:border-ink/40 ${busy ? "pointer-events-none opacity-50" : ""}`}>
                {busy === "upload" ? "Uploading…" : "⬆ Upload a logo"}
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp,image/gif"
                  className="sr-only"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) upload(f);
                  }}
                />
              </label>
              {brand.logo_url && (
                <Button variant="danger" onClick={() => setRemoving(true)} disabled={!!busy}>
                  Remove logo
                </Button>
              )}
              <Link href={`/admin/product-order?key=brand:${brand.id}`} className="ms-auto text-sm underline">
                Order this brand&apos;s products →
              </Link>
            </div>
          )}
          <ErrorNote error={error} />
        </div>
      </div>

      {found && (
        <div className="mt-5 rounded-2xl bg-bg p-4">
          <p className="mb-3 text-sm text-ink-muted">
            Found on <span className="font-medium text-ink">{found.website}</span>, best first. Pick the one that looks right — it&apos;s copied to Wardrobe so the site never loads it from the brand&apos;s server.
          </p>
          {found.candidates.length === 0 ? (
            <p className="text-sm">No logo found on the home page. Upload one instead.</p>
          ) : (
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {found.candidates
                .filter((c) => !broken.has(c.url))
                .map((c) => (
                  <li key={c.url} className="flex flex-col gap-2 rounded-2xl border border-line bg-card p-3">
                    <div className="grid h-24 place-items-center overflow-hidden rounded-xl bg-[repeating-conic-gradient(#f1efec_0_25%,#fff_0_50%)] bg-[length:14px_14px] p-2">
                      <img
                        src={c.url}
                        alt=""
                        referrerPolicy="no-referrer"
                        className="max-h-full max-w-full object-contain"
                        onError={() => setBroken((b) => new Set(b).add(c.url))}
                      />
                    </div>
                    <p className="truncate text-xs text-ink-muted" title={c.url}>{c.source}</p>
                    <Button variant="secondary" onClick={() => use(c.url)} disabled={!!busy}>
                      {busy === c.url ? "Saving…" : "Use this"}
                    </Button>
                  </li>
                ))}
            </ul>
          )}
          <button type="button" className="mt-3 text-sm text-ink-muted underline" onClick={() => setFound(null)}>
            Close
          </button>
        </div>
      )}

      {removing && (
        <ConfirmDialog
          title="Remove this logo?"
          confirmLabel="Remove logo"
          onCancel={() => setRemoving(false)}
          onConfirm={async () => {
            await run("remove", async () => {
              await adminFetch(`/brands/${brand.id}/logo`, { method: "DELETE" });
              onChanged(null);
            });
            setRemoving(false);
          }}
        >
          <p>The site goes back to showing the brand&apos;s first letter until you add a new logo.</p>
        </ConfirmDialog>
      )}
    </Card>
  );
}
