"use client";

import { useEffect, useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Button, ConfirmDialog, ErrorNote, PageHeader, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin } from "@/lib/adminApi";

interface VisionStatus {
  model: string;
  loaded: boolean;
  settings: { auto_index: boolean; include_store_photos: boolean };
  coverage: { live_images: number; indexed: number; waiting: number; excluded: number; kept_files: number };
  run: {
    running: boolean;
    mode: string | null;
    total: number;
    done: number;
    embedded: number;
    failed: number;
    started_at: string | null;
    finished_at: string | null;
    last_result: { embedded?: number; failed?: number; stopped?: boolean; error?: string; mode?: string } | null;
    recent_failures: { url: string; error: string }[];
    queued_products: number;
  };
}

function Stat({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <div className="admin-card p-4">
      <p className="text-xs uppercase tracking-wider text-ink-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold tabular-nums">{value.toLocaleString("en")}</p>
      {hint && <p className="mt-1 text-xs text-ink-muted">{hint}</p>}
    </div>
  );
}

function Toggle({
  label,
  hint,
  checked,
  disabled,
  onChange,
}: {
  label: string;
  hint: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className={`flex items-start justify-between gap-4 rounded-xl border border-line p-4 ${disabled ? "opacity-60" : "cursor-pointer"}`}>
      <span>
        <span className="block font-medium">{label}</span>
        <span className="mt-1 block text-sm text-ink-muted">{hint}</span>
      </span>
      <span className="relative mt-1 inline-flex shrink-0">
        <input
          type="checkbox"
          className="peer sr-only"
          checked={checked}
          disabled={disabled}
          onChange={(e) => onChange(e.target.checked)}
        />
        <span className="h-6 w-11 rounded-full bg-line transition peer-checked:bg-ink peer-focus-visible:ring-2 peer-focus-visible:ring-ink" />
        <span className="absolute left-0.5 top-0.5 size-5 rounded-full bg-bg shadow transition peer-checked:translate-x-5" />
      </span>
    </label>
  );
}

export default function PhotoSearchPage() {
  const user = useCurrentUser();
  const { data, error, reload, setData } = useAdmin<VisionStatus>("/vision");
  const [msg, setMsg] = useState<string | null>(null);
  const [confirmRebuild, setConfirmRebuild] = useState(false);
  const running = !!data?.run.running;

  // Live progress while a run is going; a slow refresh otherwise.
  useEffect(() => {
    const id = setInterval(reload, running ? 2000 : 15000);
    return () => clearInterval(id);
  }, [running, reload]);

  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try {
      await fn();
      setMsg(ok);
      await reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const saveSetting = (key: keyof VisionStatus["settings"], value: boolean) =>
    act(async () => {
      const next = await adminFetch<VisionStatus>("/vision/settings", { method: "PATCH", json: { [key]: value } });
      setData(next);
    }, "Saved.");

  if (!data) return <><PageHeader title="Photo search" /><ErrorNote error={error} /></>;
  const { coverage: c, run, settings } = data;
  const pct = run.total ? Math.round((run.done / run.total) * 100) : 0;
  const editor = canEdit(user);
  const admin = user?.role === "admin";

  return (
    <>
      <PageHeader title="Photo search" />
      <p className="mb-6 max-w-3xl text-base text-ink-muted">
        Shoppers can search by photo only for products whose photos are indexed. Only photos of{" "}
        <b>live</b> products (active product + active brand) are indexed. Downloaded files are kept under{" "}
        <code className="bg-surface px-1">backend/media/indexed</code>, so a rebuild doesn&apos;t download them again; the
        site still shows each photo from the store.
      </p>
      <ErrorNote error={error} />

      <section className="mb-6 rounded-xl border border-line p-4 text-base">
        Model <code className="bg-surface px-1">{data.model}</code> —{" "}
        {data.loaded ? <span className="text-ok">loaded and ready</span> : <span className="text-sale">not loaded (check the API terminal)</span>}
      </section>

      <div className="mb-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Stat label="Live photos" value={c.live_images} />
        <Stat label="Searchable" value={c.indexed} />
        <Stat label="Waiting" value={c.waiting} hint="Press “Index waiting photos”" />
        <Stat label="Excluded" value={c.excluded} hint={c.excluded ? "Store photos are switched off" : undefined} />
        <Stat label="Kept files" value={c.kept_files} />
      </div>

      <section className="mb-8 rounded-xl border border-line p-5">
        <h2 className="text-lg font-semibold">Indexing</h2>
        {running ? (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2 text-base">
              <span>
                {run.mode === "rebuild" ? "Rebuilding" : run.mode === "products" ? "Indexing newly published products" : "Indexing waiting photos"}…{" "}
                {run.done.toLocaleString("en")} / {run.total.toLocaleString("en")}
              </span>
              <span className="text-sm text-ink-muted">
                {run.embedded} indexed · {run.failed} failed
              </span>
            </div>
            <div className="h-3 overflow-hidden rounded-full bg-surface" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
              <div className="h-full rounded-full bg-ink transition-[width] duration-500" style={{ width: `${pct}%` }} />
            </div>
            {editor && (
              <Button variant="secondary" onClick={() => act(() => adminFetch("/vision/stop", { method: "POST" }), "Stopping after the current batch…")}>
                Stop
              </Button>
            )}
          </div>
        ) : (
          <div className="mt-4 flex flex-wrap gap-3">
            {editor && (
              <>
                <Button
                  disabled={!data.loaded || c.waiting === 0}
                  className="!px-5 !py-2.5 !text-base"
                  onClick={() => act(() => adminFetch("/vision/reindex?mode=missing", { method: "POST" }), "Indexing started.")}
                >
                  Index waiting photos ({c.waiting.toLocaleString("en")})
                </Button>
                <Button variant="danger" disabled={!data.loaded} className="!px-5 !py-2.5 !text-base" onClick={() => setConfirmRebuild(true)}>
                  Rebuild everything
                </Button>
              </>
            )}
            {!editor && <p className="text-sm text-ink-muted">Your role can view the index but not run it.</p>}
          </div>
        )}
        {run.queued_products > 0 && (
          <p className="mt-3 text-sm text-ink-muted">{run.queued_products} newly published product(s) will be indexed right after this run.</p>
        )}
        {run.finished_at && run.last_result && (
          <p className="mt-4 text-sm text-ink-muted">
            Last run {fmtDate(run.finished_at)}:{" "}
            {run.last_result.error
              ? `failed — ${run.last_result.error}`
              : `${run.last_result.embedded ?? 0} indexed, ${run.last_result.failed ?? 0} failed${run.last_result.stopped ? " (stopped)" : ""}.`}
          </p>
        )}
        {run.recent_failures.length > 0 && (
          <details className="mt-3 text-sm">
            <summary className="cursor-pointer">Photos that couldn&apos;t be read ({run.recent_failures.length})</summary>
            <ul className="mt-2 space-y-1">
              {run.recent_failures.map((f) => (
                <li key={f.url} className="break-all text-ink-muted">
                  {f.url} — {f.error}
                </li>
              ))}
            </ul>
          </details>
        )}
        {msg && <p className="mt-3 text-sm">{msg}</p>}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Settings {!admin && <span className="text-sm font-normal text-ink-muted">(admins only)</span>}</h2>
        <Toggle
          label="Index automatically when a product goes live"
          hint="Publishing a product, publishing a brand's products, or activating a brand indexes their photos right away."
          checked={settings.auto_index}
          disabled={!admin}
          onChange={(v) => saveSetting("auto_index", v)}
        />
        <Toggle
          label="Include store photos"
          hint="Photos from brands' websites (shown on the site as links). Off = only photos a brand sent you or you uploaded."
          checked={settings.include_store_photos}
          disabled={!admin}
          onChange={(v) => saveSetting("include_store_photos", v)}
        />
      </section>

      {confirmRebuild && (
        <ConfirmDialog
          title="Rebuild the whole photo index?"
          confirmLabel="Rebuild"
          onCancel={() => setConfirmRebuild(false)}
          onConfirm={() => {
            setConfirmRebuild(false);
            act(() => adminFetch("/vision/reindex?mode=rebuild", { method: "POST" }), "Rebuild started.");
          }}
        >
          <p>
            Every photo of a live product is indexed again. Photo search keeps working but may return fewer results until it
            finishes. Kept files are reused, so most photos aren&apos;t downloaded again.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
