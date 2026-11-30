"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Cropper, { type Area } from "react-easy-crop";

import { ImageSearchError, searchByImage, type DetectedCategory, type ImageSearchResult } from "@/lib/api";
import { localized } from "@/lib/format";
import { cropToJpeg } from "@/lib/imageCrop";
import { t, type Locale } from "@/lib/i18n";

import { MATERIALS } from "./Filters";
import { ArrowIcon, CameraIcon, CloseIcon } from "./Icons";
import { ProductGrid } from "./ProductCard";

type Phase = "pick" | "crop" | "searching" | "results";

export function ImageSearch({ locale }: { locale: Locale }) {
  const d = t(locale);
  const s = d.imageSearch;
  const [phase, setPhase] = useState<Phase>("pick");
  const [src, setSrc] = useState<string | null>(null);
  const [crop, setCrop] = useState({ x: 0, y: 0 });
  const [zoom, setZoom] = useState(1);
  const [area, setArea] = useState<Area | null>(null);
  const [materials, setMaterials] = useState<string[]>([]);
  const [result, setResult] = useState<ImageSearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [lastBlob, setLastBlob] = useState<Blob | null>(null);
  // A category the shopper chose to narrow to (from the "looks like …" suggestion).
  const [only, setOnly] = useState<DetectedCategory | null>(null);
  const cameraRef = useRef<HTMLInputElement>(null);
  const uploadRef = useRef<HTMLInputElement>(null);

  // Release the object URL when the photo changes or the page unmounts.
  useEffect(() => () => void (src && URL.revokeObjectURL(src)), [src]);

  const onFile = (file: File | undefined) => {
    if (!file || !file.type.startsWith("image/")) return;
    setError(null);
    setResult(null);
    setCrop({ x: 0, y: 0 });
    setZoom(1);
    setSrc(URL.createObjectURL(file));
    setPhase("crop");
  };

  const onCropComplete = useCallback((_: Area, pixels: Area) => setArea(pixels), []);

  const search = async (blob: Blob, narrowTo: DetectedCategory | null) => {
    setPhase("searching");
    setError(null);
    try {
      const params: Record<string, string | string[]> = { material: materials, page_size: "24" };
      if (narrowTo) params.category = narrowTo.slug;
      setResult(await searchByImage(blob, params));
      setOnly(narrowTo);
      setPhase("results");
    } catch (err) {
      setError(err instanceof ImageSearchError && err.status === 422 ? s.invalid : s.unavailable);
      setPhase(src ? "crop" : "pick");
    }
  };

  const run = async () => {
    if (!src || !area) return;
    const blob = await cropToJpeg(src, area);
    setLastBlob(blob);
    await search(blob, null);
  };

  const toggleMaterial = (key: string) =>
    setMaterials((m) => (m.includes(key) ? m.filter((k) => k !== key) : [...m, key]));

  const reset = () => {
    setSrc(null);
    setResult(null);
    setLastBlob(null);
    setPhase("pick");
  };

  return (
    <div className="space-y-10">
      <header data-enter className="mx-auto max-w-2xl space-y-4 text-center">
        <p style={{ "--i": 0 } as React.CSSProperties} className="text-xs uppercase tracking-[0.28em] text-ink-muted">
          Wardrobe Lens
        </p>
        <h1 style={{ "--i": 1 } as React.CSSProperties} className="font-display text-5xl md:text-6xl">
          {s.title}
        </h1>
        <p style={{ "--i": 2 } as React.CSSProperties} className="text-ink-soft">
          {s.intro}
        </p>
      </header>

      {/* capture="environment" opens the rear camera on phones; desktops show a file picker. */}
      <input ref={cameraRef} type="file" accept="image/*" capture="environment" hidden onChange={(e) => onFile(e.target.files?.[0])} />
      <input ref={uploadRef} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => onFile(e.target.files?.[0])} />

      {phase === "pick" && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            onFile(e.dataTransfer.files?.[0]);
          }}
          className={`mx-auto flex max-w-2xl flex-col items-center gap-6 rounded-[var(--radius-l)] border-2 border-dashed px-6 py-14 text-center transition-colors duration-300 ${
            dragging ? "border-ink bg-card" : "border-line bg-card/50"
          }`}
        >
          <span className="grid size-16 place-items-center rounded-full bg-ink text-bg">
            <CameraIcon className="size-7" />
          </span>
          <div className="flex w-full max-w-md flex-col gap-3 sm:flex-row">
            <button onClick={() => cameraRef.current?.click()} className="btn btn-primary flex-1 !min-h-12">
              <CameraIcon /> {s.takePhoto}
            </button>
            <button onClick={() => uploadRef.current?.click()} className="btn btn-ghost flex-1 !min-h-12">
              {s.upload}
            </button>
          </div>
          <p className="text-sm text-ink-muted">{s.dropHint}</p>
          <p className="text-xs text-ink-muted">{s.privacy}</p>
          {error && <p role="alert" className="text-sm text-sale">{error}</p>}
        </div>
      )}

      {src && (phase === "crop" || phase === "searching") && (
        <div className="mx-auto grid max-w-4xl gap-8 md:grid-cols-[1.1fr_1fr] md:items-start">
          <div className="space-y-3">
            <div className="relative aspect-[3/4] w-full overflow-hidden rounded-[var(--radius-l)] bg-surface">
              <Cropper
                image={src}
                crop={crop}
                zoom={zoom}
                aspect={3 / 4}
                onCropChange={setCrop}
                onZoomChange={setZoom}
                onCropComplete={onCropComplete}
              />
              {phase === "searching" && (
                <div className="pointer-events-none absolute inset-0 grid place-items-center bg-bg/40 backdrop-blur-[2px]">
                  <span className="size-10 animate-spin rounded-full border-2 border-ink border-t-transparent" />
                </div>
              )}
            </div>
            <input
              type="range"
              min={1}
              max={4}
              step={0.05}
              value={zoom}
              onChange={(e) => setZoom(Number(e.target.value))}
              aria-label="Zoom"
              className="w-full accent-ink"
            />
            <p className="text-center text-xs text-ink-muted">{s.cropHint}</p>
          </div>

          <div className="space-y-6">
            <fieldset>
              <legend className="mb-3 text-xs uppercase tracking-[0.2em] text-ink-muted">{s.materialOptional}</legend>
              <div className="flex flex-wrap gap-2">
                {MATERIALS.map(([key, en, ar]) => {
                  const on = materials.includes(key);
                  return (
                    <button key={key} type="button" aria-pressed={on} onClick={() => toggleMaterial(key)} className="chip">
                      {locale === "ar" ? ar : en}
                    </button>
                  );
                })}
              </div>
            </fieldset>

            {error && (
              <p role="alert" className="text-sm text-sale">
                {error}
              </p>
            )}

            <div className="flex flex-col gap-3">
              <button onClick={run} disabled={phase === "searching" || !area} className="btn btn-primary !min-h-14 text-base">
                {phase === "searching" ? s.searching : s.search} <ArrowIcon />
              </button>
              <button onClick={reset} className="btn btn-ghost">
                {s.another}
              </button>
            </div>
            <p className="text-xs text-ink-muted">{s.privacy}</p>
          </div>
        </div>
      )}

      {phase === "results" && result && (
        <section className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-5">
            <div className="flex flex-wrap items-center gap-3">
              <p className="font-display text-2xl">{s.results(result.total)}</p>
              {only ? (
                <span className="chip is-on">
                  {s.showing}: {localized(locale, only.name_en, only.name_ar)}
                  <button
                    type="button"
                    aria-label={s.showAll}
                    onClick={() => lastBlob && search(lastBlob, null)}
                    className="-me-3 grid size-[44px] shrink-0 place-items-center rounded-full hover:bg-bg/20"
                  >
                    <CloseIcon className="size-3" />
                  </button>
                </span>
              ) : (
                result.detected && (
                  <button
                    type="button"
                    onClick={() => lastBlob && result.detected && search(lastBlob, result.detected)}
                    className="chip min-h-[44px]"
                  >
                    {s.looksLike}: {localized(locale, result.detected.name_en, result.detected.name_ar)} ·{" "}
                    <span className="underline underline-offset-4">{s.showOnly}</span>
                  </button>
                )
              )}
            </div>
            <button onClick={reset} className="btn btn-ghost">
              <CameraIcon /> {s.another}
            </button>
          </div>
          {result.items.length > 0 ? (
            <ProductGrid products={result.items} locale={locale} />
          ) : (
            <p className="py-20 text-center text-ink-muted">{d.noResults}</p>
          )}
        </section>
      )}
    </div>
  );
}
