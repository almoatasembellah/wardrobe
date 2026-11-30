"use client";

/* eslint-disable @next/next/no-img-element -- retailer images */

import Link from "next/link";
import { useEffect, useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Button, Card, ErrorNote, Input, PageHeader, Pager, Select, fmtDate } from "@/components/admin/ui";
import { adminFetch, mediaSrc, useAdmin, type ChangeItem, type EditProduct, type EditVariant, type Page, type SyncStatus } from "@/lib/adminApi";

const KIND: Record<string, { label: string; tone: string }> = {
  price_down: { label: "Price ↓", tone: "bg-green-100 text-green-900" },
  price_up: { label: "Price ↑", tone: "bg-amber-100 text-amber-900" },
  discount_started: { label: "Discount on", tone: "bg-[var(--accent-soft)] text-[var(--accent)]" },
  discount_ended: { label: "Discount off", tone: "bg-neutral-200 text-neutral-700" },
  sold_out: { label: "Sold out", tone: "bg-red-100 text-red-900" },
  back_in_stock: { label: "Back in stock", tone: "bg-blue-100 text-blue-900" },
};

const money = (v: string | null) => (v === null ? "—" : Number(v).toLocaleString("en"));

// ---------------------------------------------------------------- refresh card

function RefreshCard({ editor, admin }: { editor: boolean; admin: boolean }) {
  const { data, error, reload, setData } = useAdmin<SyncStatus>("/updates/status");
  const [msg, setMsg] = useState<string | null>(null);
  const running = !!data?.run.running;

  useEffect(() => {
    const id = setInterval(reload, running ? 2500 : 20000);
    return () => clearInterval(id);
  }, [running, reload]);

  if (!data) return <ErrorNote error={error} />;
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      setMsg(ok);
      await reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    }
  };
  const pct = data.run.total ? Math.round((data.run.done / data.run.total) * 100) : 0;

  return (
    <Card className="mb-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">Refresh from the stores</h2>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            Re-reads every brand&apos;s store for new prices, discounts and sold-out sizes. Sizes you edited by hand (🔒) keep your values.
          </p>
        </div>
        {editor && !running && (
          <Button variant="accent" className="!min-h-11 !px-5 !text-base" onClick={() => act(() => adminFetch("/updates/refresh", { method: "POST", json: {} }), "Refresh started.")}>
            Refresh all stores now
          </Button>
        )}
      </div>

      {running ? (
        <div className="mt-5 space-y-2">
          <div className="flex flex-wrap justify-between gap-2 text-[15px]">
            <span>
              Checking <b>{data.run.current ?? "…"}</b> — {data.run.done} / {data.run.total} stores
            </span>
            {editor && (
              <Button variant="secondary" onClick={() => act(() => adminFetch("/updates/stop", { method: "POST" }), "Stopping after the current store…")}>
                Stop
              </Button>
            )}
          </div>
          <div className="h-3 overflow-hidden rounded-full bg-bg" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
            <div className="h-full rounded-full bg-[var(--accent)] transition-[width] duration-500" style={{ width: `${Math.max(4, pct)}%` }} />
          </div>
        </div>
      ) : (
        data.run.finished_at && (
          <p className="mt-4 text-sm text-ink-muted">
            Last refresh {fmtDate(data.run.finished_at)} ({data.run.trigger === "schedule" ? "nightly" : "by hand"}):{" "}
            {data.run.results.map((r) => `${r.brand} ${r.status}`).join(" · ") || "no stores"}
          </p>
        )
      )}

      <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-2xl bg-bg p-4">
        <label className={`flex items-center gap-3 text-[15px] ${admin ? "cursor-pointer" : "opacity-60"}`}>
          <input
            type="checkbox"
            disabled={!admin}
            checked={data.settings.auto_enabled}
            onChange={async (e) => setData(await adminFetch<SyncStatus>("/updates/settings", { method: "PATCH", json: { auto_enabled: e.target.checked } }))}
            className="size-5 accent-[var(--accent)]"
          />
          Refresh automatically every night at
        </label>
        <Select
          disabled={!admin || !data.settings.auto_enabled}
          value={String(data.settings.hour)}
          onChange={async (e) => setData(await adminFetch<SyncStatus>("/updates/settings", { method: "PATCH", json: { hour: Number(e.target.value) } }))}
          options={Array.from({ length: 24 }, (_, h) => [String(h), `${String(h).padStart(2, "0")}:00 Cairo`] as [string, string])}
          className="!w-40"
          aria-label="Hour"
        />
        <span className="text-sm text-ink-muted">
          {data.next_run ? `Next: ${fmtDate(data.next_run)}` : "Automatic refresh is off."}
          {!admin && " (admins can change this)"}
        </span>
      </div>

      {data.sources.length > 0 && (
        <details className="mt-4">
          <summary className="cursor-pointer text-sm text-ink-muted">Stores ({data.sources.length})</summary>
          <ul className="mt-3 divide-y divide-line">
            {data.sources.map((src) => (
              <li key={src.source_id} className="flex flex-wrap items-center justify-between gap-3 py-2.5 text-sm">
                <span className="min-w-0">
                  <Link href={`/admin/brands/${src.brand_id}`} className="font-medium hover:underline">{src.brand_name}</Link>
                  <span className="text-ink-muted"> · last checked {fmtDate(src.last_checked_at)}{src.last_status ? ` · ${src.last_status}` : ""}</span>
                </span>
                {editor && !running && (
                  <Button variant="secondary" onClick={() => act(() => adminFetch("/updates/refresh", { method: "POST", json: { brand_id: src.brand_id } }), `Refreshing ${src.brand_name}…`)}>
                    Refresh this store
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
      {msg && <p className="mt-3 text-sm">{msg}</p>}
    </Card>
  );
}

// ---------------------------------------------------------------- changes tab

function Changes() {
  const [days, setDays] = useState("7");
  const [kind, setKind] = useState("");
  const { data, error } = useAdmin<{ items: ChangeItem[]; counts: Record<string, number> }>(
    `/updates/changes?days=${days}${kind ? `&kind=${kind}` : ""}`,
  );
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <button type="button" onClick={() => setKind("")} className={`min-h-10 rounded-full px-4 text-sm ${!kind ? "bg-ink text-white" : "border border-line bg-card"}`}>
          All
        </button>
        {Object.entries(KIND).map(([k, v]) => (
          <button key={k} type="button" onClick={() => setKind(k)} className={`min-h-10 rounded-full px-4 text-sm ${kind === k ? "bg-ink text-white" : "border border-line bg-card"}`}>
            {v.label} {data?.counts[k] ? <span className="opacity-60">{data.counts[k]}</span> : null}
          </button>
        ))}
        <Select value={days} onChange={(e) => setDays(e.target.value)} options={[["1", "Last 24 hours"], ["7", "Last 7 days"], ["30", "Last 30 days"]]} className="!w-44 ms-auto" aria-label="Period" />
      </div>
      <ErrorNote error={error} />
      {data && data.items.length === 0 && <div className="admin-card p-10 text-center text-ink-muted">No price or stock changes in this period.</div>}
      {data && data.items.length > 0 && (
        <ul className="grid gap-2">
          {data.items.map((c, i) => (
            <li key={i} className="admin-card flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3">
              <div className="flex flex-wrap gap-1.5">
                {c.kinds.map((k) => (
                  <span key={k} className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${KIND[k]?.tone}`}>{KIND[k]?.label ?? k}</span>
                ))}
              </div>
              <div className="min-w-0 flex-1">
                <Link href={`/admin/products/${c.product_id}`} className="font-medium hover:underline">{c.product}</Link>
                <span className="text-sm text-ink-muted"> · {c.brand}{c.size ? ` · size ${c.size}` : ""}{c.color ? ` · ${c.color}` : ""}</span>
              </div>
              <div className="text-sm tabular-nums">
                {c.price[0] !== c.price[1] && <span><s className="text-ink-muted">{money(c.price[0])}</s> → <b>{money(c.price[1])}</b> EGP</span>}
                {c.price[0] === c.price[1] && c.original_price[0] !== c.original_price[1] && (
                  <span>was-price {money(c.original_price[0])} → {money(c.original_price[1])}</span>
                )}
              </div>
              <span className="w-full text-xs text-ink-muted md:w-auto">{fmtDate(c.at)}</span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

// ---------------------------------------------------------------- edit tab

function VariantRow({ v, editor, onSaved }: { v: EditVariant; editor: boolean; onSaved: (v: EditVariant) => void }) {
  const [price, setPrice] = useState(v.price ?? "");
  const [orig, setOrig] = useState(v.original_price ?? "");
  const [msg, setMsg] = useState<string | null>(null);
  const dirty = price !== (v.price ?? "") || orig !== (v.original_price ?? "");
  const soldOut = v.availability === "unavailable";
  const pct = v.price && v.original_price && Number(v.original_price) > Number(v.price) ? Math.round((1 - Number(v.price) / Number(v.original_price)) * 100) : 0;

  const save = async (json: Record<string, unknown>) => {
    try {
      onSaved(await adminFetch<EditVariant>(`/variants/${v.id}`, { method: "PATCH", json }));
      setMsg(null);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <tr className={soldOut ? "bg-red-50/40" : ""}>
      <td className="px-3">
        <span className="font-medium">{[v.size, v.raw_color].filter(Boolean).join(" · ") || "Default"}</span>
        {v.manual_override && (
          <button
            type="button"
            disabled={!editor}
            title="Edited by hand: store refreshes keep your values. Click to let the store update it again."
            onClick={() => save({ manual_override: false })}
            className="ms-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-900 hover:bg-amber-200"
          >
            🔒 manual
          </button>
        )}
      </td>
      <td className="px-3">
        <Input aria-label="Price" inputMode="decimal" disabled={!editor} value={price} onChange={(e) => setPrice(e.target.value)} className="!w-28" />
      </td>
      <td className="px-3">
        <Input aria-label="Price before discount" inputMode="decimal" disabled={!editor} value={orig} placeholder="no discount" onChange={(e) => setOrig(e.target.value)} className="!w-32" />
      </td>
      <td className="px-3 text-sm">{pct ? <span className="rounded-full bg-[var(--accent-soft)] px-2 py-0.5 font-medium text-[var(--accent)]">−{pct}%</span> : "—"}</td>
      <td className="px-3">
        <label className={`inline-flex items-center gap-2 text-sm ${editor ? "cursor-pointer" : ""}`}>
          <input type="checkbox" disabled={!editor} checked={!soldOut} onChange={(e) => save({ availability: e.target.checked ? "available" : "unavailable" })} className="size-5 accent-[var(--accent)]" />
          {soldOut ? <span className="text-sale">Sold out</span> : "In stock"}
        </label>
      </td>
      <td className="px-3 text-end">
        {editor && dirty && (
          <Button
            onClick={() =>
              save(
                orig.trim()
                  ? { price: price || null, original_price: orig }
                  : { price: price || null, clear_original_price: true },
              )
            }
          >
            Save
          </Button>
        )}
        {msg && <p className="mt-1 text-xs text-sale">{msg}</p>}
      </td>
    </tr>
  );
}

function Edit({ editor }: { editor: boolean }) {
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [show, setShow] = useState("all");
  const [page, setPage] = useState(1);
  const { data, error, setData } = useAdmin<Page<EditProduct>>(
    `/updates/products?page=${page}&show=${show}${search ? `&q=${encodeURIComponent(search)}` : ""}`,
  );

  const replace = (p: EditProduct) => data && setData({ ...data, items: data.items.map((x) => (x.id === p.id ? p : x)) });
  const replaceVariant = (pid: string, v: EditVariant) =>
    data && setData({ ...data, items: data.items.map((x) => (x.id === pid ? { ...x, variants: x.variants.map((y) => (y.id === v.id ? v : y)) } : x)) });

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        {[["all", "All"], ["sold_out", "Has sold-out sizes"], ["discounted", "On discount"], ["manual", "Edited by hand"]].map(([k, label]) => (
          <button key={k} type="button" onClick={() => { setShow(k); setPage(1); }} className={`min-h-10 rounded-full px-4 text-sm ${show === k ? "bg-ink text-white" : "border border-line bg-card"}`}>
            {label}
          </button>
        ))}
        <form className="ms-auto w-full sm:w-72" onSubmit={(e) => { e.preventDefault(); setSearch(q.trim()); setPage(1); }}>
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search product or brand" />
        </form>
      </div>
      <ErrorNote error={error} />
      {data && data.items.length === 0 && <div className="admin-card p-10 text-center text-ink-muted">No products here.</div>}
      <div className="grid gap-4">
        {data?.items.map((p) => (
          <div key={p.id} className="admin-card overflow-hidden">
            <div className="flex flex-wrap items-center gap-4 border-b border-line p-4">
              <div className="size-14 shrink-0 overflow-hidden rounded-xl bg-bg">
                {p.image_url && <img src={mediaSrc(p.image_url)} alt="" className="size-full object-cover" />}
              </div>
              <div className="min-w-0 flex-1">
                <Link href={`/admin/products/${p.id}`} className="font-semibold hover:underline">{p.name}</Link>
                <p className="text-sm text-ink-muted">{p.brand_name} · {p.status} · {p.variants.length} size(s)</p>
              </div>
              {editor && (
                <div className="flex gap-2">
                  <Button variant="secondary" onClick={async () => replace(await adminFetch<EditProduct>(`/updates/products/${p.id}/stock`, { method: "POST", json: { availability: "available" } }))}>
                    All in stock
                  </Button>
                  <Button variant="danger" onClick={async () => replace(await adminFetch<EditProduct>(`/updates/products/${p.id}/stock`, { method: "POST", json: { availability: "unavailable" } }))}>
                    All sold out
                  </Button>
                </div>
              )}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-[14.5px] [&_td]:py-2.5">
                <thead className="text-left text-xs uppercase tracking-wider text-ink-muted">
                  <tr>
                    <th className="px-3 py-2 font-medium">Size</th>
                    <th className="px-3 py-2 font-medium">Price (EGP)</th>
                    <th className="px-3 py-2 font-medium">Before discount</th>
                    <th className="px-3 py-2 font-medium">Discount</th>
                    <th className="px-3 py-2 font-medium">Stock</th>
                    <th className="px-3 py-2" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {p.variants.map((v) => (
                    <VariantRow key={`${v.id}-${v.price}-${v.original_price}-${v.availability}-${v.manual_override}`} v={v} editor={editor} onSaved={(nv) => replaceVariant(p.id, nv)} />
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </div>
      {data && data.items.length > 0 && <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />}
    </>
  );
}

// ---------------------------------------------------------------- page

export default function PricesPage() {
  const user = useCurrentUser();
  const [tab, setTab] = useState<"edit" | "changes">("edit");
  const editor = canEdit(user);
  return (
    <>
      <PageHeader title="Prices & stock" subtitle="Keep prices, discounts and sizes up to date — from the stores automatically, or by hand. Changes show on the site right away." />
      <RefreshCard editor={editor} admin={user?.role === "admin"} />
      <div className="mb-5 inline-flex rounded-full border border-line bg-card p-1" role="tablist">
        {([["edit", "Edit prices & sizes"], ["changes", "What changed"]] as const).map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} type="button" onClick={() => setTab(k)} className={`min-h-10 rounded-full px-5 text-sm font-medium transition ${tab === k ? "bg-ink text-white" : "text-ink-muted hover:text-ink"}`}>
            {label}
          </button>
        ))}
      </div>
      {tab === "edit" ? <Edit editor={editor} /> : <Changes />}
    </>
  );
}
