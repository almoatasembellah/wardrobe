"use client";

/* eslint-disable @next/next/no-img-element -- retailer images */

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type ReactNode } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { SortList } from "@/components/admin/SortList";
import { Button, Card, ErrorNote, PageHeader, Select, inputClass } from "@/components/admin/ui";
import { adminFetch, mediaSrc, useAdmin } from "@/lib/adminApi";

interface Item {
  id: string;
  name: string;
  brand: string;
  image: string | null;
  visible: boolean;
  status: string;
}

interface OrderView {
  key: string;
  label: string;
  pinned: Item[];
  others: Item[];
  counts: Record<string, number>;
  categories: { id: string; parent_id: string | null; name_en: string; name_ar: string }[];
  brands: { id: string; name: string; logo_url: string | null }[];
  limit: number;
}

const HOME_LISTS: [string, string, string][] = [
  ["featured", "Featured products", "Home page section"],
  ["new_arrivals", "New arrivals", "Home page section; the rest are the newest"],
  ["on_sale", "On sale", "Home page section and the On sale products page"],
];

function Thumb({ item }: { item: Item }) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <div className="aspect-[3/4] w-10 shrink-0 overflow-hidden rounded-lg bg-bg">
        {item.image && <img src={mediaSrc(item.image)} alt="" className="size-full object-cover" />}
      </div>
      <div className="min-w-0">
        <p className="truncate font-medium">{item.name}</p>
        <p className="truncate text-sm text-ink-muted">
          {item.brand}
          {!item.visible && <span className="ms-2 text-sale">· hidden on the site ({item.status})</span>}
        </p>
      </div>
    </div>
  );
}

export default function ProductOrderPage() {
  return (
    <Suspense>
      <ProductOrder />
    </Suspense>
  );
}

function ProductOrder() {
  const user = useCurrentUser();
  const editable = canEdit(user);
  const params = useSearchParams();
  const router = useRouter();
  const key = params.get("key") || "all";
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setTerm(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);
  const { data, error, reload } = useAdmin<OrderView>(`/product-order?key=${encodeURIComponent(key)}${term ? `&q=${encodeURIComponent(term)}` : ""}`);
  const [msg, setMsg] = useState<string | null>(null);

  const roots = data?.categories.filter((c) => !c.parent_id) ?? [];
  const children = (id: string) => data?.categories.filter((c) => c.parent_id === id) ?? [];
  const count = (k: string) => data?.counts[k] ?? 0;
  const pinned = (k: string) => (count(k) ? ` (${count(k)} pinned)` : "");

  const pick = (k: string) => {
    router.replace(`/admin/product-order?key=${encodeURIComponent(k)}`, { scroll: false });
    setQ("");
    setTerm("");
    setMsg(null);
  };

  return (
    <>
      <PageHeader title="Product order" subtitle="Choose which products show first in every list on the site — home page sections, categories and brands — and in what order." />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,17rem)_minmax(0,1fr)]">
        <Card className="h-fit lg:sticky lg:top-6 lg:max-h-[calc(100dvh-3rem)] lg:overflow-y-auto">
          <p className="mb-3 text-xs font-medium uppercase tracking-wider text-ink-muted">Which list</p>
          <div className="lg:hidden">
            <Select
              value={key}
              aria-label="Which list"
              onChange={(e) => pick(e.target.value)}
              options={[
                ...HOME_LISTS.map(([k, name]) => [k, `Home · ${name}${pinned(k)}`] as [string, string]),
                ["all", `All products${pinned("all")}`],
                ...roots.flatMap((r) =>
                  [r, ...children(r.id)].map((c) => [c.id, `${c.parent_id ? "— " : "Category · "}${c.name_en} · ${c.name_ar}${pinned(c.id)}`] as [string, string]),
                ),
                ...(data?.brands ?? []).map((b) => [`brand:${b.id}`, `Brand · ${b.name}${pinned(`brand:${b.id}`)}`] as [string, string]),
              ]}
            />
          </div>
          <div className="hidden space-y-5 text-sm lg:block">
            <Group title="Home page">
              {HOME_LISTS.map(([k, name]) => (
                <CatButton key={k} active={key === k} onClick={() => pick(k)} name={name} count={count(k)} />
              ))}
            </Group>
            <Group title="Products page">
              <CatButton active={key === "all"} onClick={() => pick("all")} name="All products" count={count("all")} />
            </Group>
            <Group title="Categories">
              {roots.map((r) => (
                <li key={r.id}>
                  <ul className="space-y-1">
                    <CatButton active={key === r.id} onClick={() => pick(r.id)} name={r.name_en} sub={r.name_ar} count={count(r.id)} />
                    {children(r.id).map((ch) => (
                      <CatButton key={ch.id} indent active={key === ch.id} onClick={() => pick(ch.id)} name={ch.name_en} sub={ch.name_ar} count={count(ch.id)} />
                    ))}
                  </ul>
                </li>
              ))}
            </Group>
            <Group title="Brands">
              {(data?.brands ?? []).map((b) => (
                <CatButton key={b.id} active={key === `brand:${b.id}`} onClick={() => pick(`brand:${b.id}`)} name={b.name} count={count(`brand:${b.id}`)} />
              ))}
            </Group>
          </div>
          <p className="mt-4 hidden text-xs leading-relaxed text-ink-muted lg:block">
            A sub-category without its own order uses its parent&apos;s. Shoppers who pick another sort (newest, price) see that sort instead.
          </p>
        </Card>

        <div className="min-w-0">
          <ErrorNote error={error} />
          {!data ? (
            <p className="text-ink-muted">Loading…</p>
          ) : (
            <Editor key={`${data.key}:${data.pinned.map((p) => p.id).join(",")}`} data={data} label={data.label} editable={editable} q={q} setQ={setQ} msg={msg} setMsg={setMsg} reload={reload} />
          )}
        </div>
      </div>
    </>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">{title}</p>
      <ul className="space-y-1">{children}</ul>
    </div>
  );
}

function CatButton({ active, onClick, name, sub, count, indent }: { active: boolean; onClick: () => void; name: string; sub?: string; count: number; indent?: boolean }) {
  return (
    <li>
      <button
        type="button"
        onClick={onClick}
        className={`flex min-h-10 w-full items-center gap-2 rounded-xl px-3 text-start transition ${indent ? "ps-7" : "font-medium"} ${active ? "bg-ink text-white" : "hover:bg-bg"}`}
      >
        <span className="min-w-0 flex-1 truncate">
          {name}
          {sub && <span className={`ms-1.5 text-xs ${active ? "text-white/60" : "text-ink-muted"}`}>{sub}</span>}
        </span>
        {count > 0 && <span className={`rounded-full px-2 text-xs ${active ? "bg-white/20" : "bg-[var(--accent)]/15 text-[var(--accent)]"}`}>{count}</span>}
      </button>
    </li>
  );
}

function Editor({
  data,
  label,
  editable,
  q,
  setQ,
  msg,
  setMsg,
  reload,
}: {
  data: OrderView;
  label: string;
  editable: boolean;
  q: string;
  setQ: (v: string) => void;
  msg: string | null;
  setMsg: (m: string | null) => void;
  reload: () => void;
}) {
  const [pinned, setPinned] = useState<Item[]>(data.pinned);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = pinned.map((p) => p.id).join() !== data.pinned.map((p) => p.id).join();
  const taken = new Set(pinned.map((p) => p.id));
  const full = pinned.length >= data.limit;

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      await adminFetch("/product-order", { method: "PUT", json: { key: data.key, product_ids: pinned.map((p) => p.id) } });
      setMsg("Saved. The site shows the new order now.");
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card>
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Shown first in {label}</h2>
            <p className="mt-1 text-sm text-ink-muted">
              Drag (or use the arrows) to set the order. Up to {data.limit} products;{" "}
              {data.key === "featured" ? "with none pinned, discounted products fill the section." : "the rest follow, newest first."}
            </p>
          </div>
          {editable && pinned.length > 0 && (
            <Button variant="secondary" onClick={() => setPinned([])}>
              Clear list
            </Button>
          )}
        </div>
        {pinned.length === 0 ? (
          <p className="rounded-2xl bg-bg px-4 py-6 text-center text-sm text-ink-muted">Nothing pinned — {data.key === "featured" ? "the section shows discounted products automatically" : `${label} shows the newest products first`}. Pin products from the list below.</p>
        ) : (
          <SortList
            items={pinned}
            keyOf={(p) => p.id}
            disabled={!editable}
            onChange={setPinned}
            render={(p) => (
              <div className="flex items-center gap-3">
                <div className="min-w-0 flex-1">
                  <Thumb item={p} />
                </div>
                {editable && (
                  <button type="button" className="text-sm text-ink-muted underline" onClick={() => setPinned(pinned.filter((x) => x.id !== p.id))}>
                    Unpin
                  </button>
                )}
              </div>
            )}
          />
        )}
      </Card>

      <Card>
        <h2 className="text-lg font-semibold">Other products in {label}</h2>
        <p className="mb-4 mt-1 text-sm text-ink-muted">Newest first. Search to find a product, then pin it.</p>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by product or brand…" className={`${inputClass} mb-4`} aria-label="Search products" />
        {data.others.length === 0 ? (
          <p className="text-sm text-ink-muted">No other products found.</p>
        ) : (
          <ul className="divide-y divide-line">
            {data.others.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <Thumb item={p} />
                </div>
                {editable && (
                  <Button variant="secondary" disabled={taken.has(p.id) || full} onClick={() => setPinned([...pinned, p])}>
                    {taken.has(p.id) ? "Pinned" : "📌 Pin"}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {editable && (
        <div className="sticky bottom-4 z-10 flex flex-wrap items-center justify-end gap-3 rounded-full border border-line bg-card/95 px-4 py-3 shadow-lg backdrop-blur">
          <ErrorNote error={error} />
          {msg && !dirty && <span className="text-sm text-ink-muted">{msg}</span>}
          {dirty && <span className="text-sm text-ink-muted">You have unsaved changes.</span>}
          <Button variant="secondary" disabled={!dirty || saving} onClick={() => setPinned(data.pinned)}>
            Undo changes
          </Button>
          <Button variant="accent" disabled={!dirty || saving} onClick={save}>
            {saving ? "Saving…" : "Save order"}
          </Button>
        </div>
      )}
    </div>
  );
}
