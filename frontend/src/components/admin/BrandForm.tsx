"use client";

import { useState } from "react";

import { Button, ErrorNote, Field, Input, Select, inputClass } from "@/components/admin/ui";
import { adminFetch, type Brand } from "@/lib/adminApi";

const STATUSES = ["pending", "verified", "active", "inactive"];

/** Create (no `brand`) or edit a brand. Empty fields are sent as null. */
export function BrandForm({ brand, onSaved }: { brand?: Brand; onSaved: (b: Brand) => void }) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  return (
    <form
      className="space-y-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        const val = (k: string) => {
          const v = String(f.get(k) ?? "").trim();
          return v === "" ? null : v;
        };
        const body: Record<string, unknown> = {
          name: val("name"),
          name_ar: val("name_ar"),
          description: val("description"),
          description_ar: val("description_ar"),
          country_of_origin: val("country_of_origin")?.toUpperCase() ?? null,
          website_url: val("website_url"),
          logo_url: val("logo_url"),
          status: val("status"),
          verification_method: val("verification_method"),
        };
        if (!brand && val("slug")) body.slug = val("slug");
        setBusy(true);
        setError(null);
        try {
          const saved = await adminFetch<Brand>(brand ? `/brands/${brand.id}` : "/brands", {
            method: brand ? "PATCH" : "POST",
            json: body,
          });
          onSaved(saved);
        } catch (err) {
          setError(err instanceof Error ? err.message : String(err));
        } finally {
          setBusy(false);
        }
      }}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name (English)">
          <Input name="name" defaultValue={brand?.name} required />
        </Field>
        <Field label="Name (Arabic)">
          <Input name="name_ar" defaultValue={brand?.name_ar ?? ""} dir="rtl" />
        </Field>
        {!brand && (
          <Field label="Slug" hint="Optional — generated from the name.">
            <Input name="slug" pattern="[a-z0-9]+(-[a-z0-9]+)*" placeholder="my-brand" />
          </Field>
        )}
        <Field label="Country of origin" hint="ISO code, e.g. EG">
          <Input name="country_of_origin" defaultValue={brand?.country_of_origin ?? "EG"} maxLength={2} />
        </Field>
        <Field label="Official website">
          <Input name="website_url" type="url" defaultValue={brand?.website_url ?? ""} placeholder="https://" />
        </Field>
        <Field label="Logo URL">
          <Input name="logo_url" type="url" defaultValue={brand?.logo_url ?? ""} placeholder="https://" />
        </Field>
        <Field label="Status" hint="Only active brands appear on the site.">
          <Select name="status" defaultValue={brand?.status ?? "pending"} options={STATUSES} />
        </Field>
        <Field label="Verification method">
          <Input name="verification_method" defaultValue={brand?.verification_method ?? ""} placeholder="e.g. official Instagram link" />
        </Field>
      </div>
      <Field label="Description (English)">
        <textarea name="description" rows={3} defaultValue={brand?.description ?? ""} className={inputClass} />
      </Field>
      <Field label="Description (Arabic)">
        <textarea name="description_ar" rows={3} dir="rtl" defaultValue={brand?.description_ar ?? ""} className={inputClass} />
      </Field>
      <ErrorNote error={error} />
      <Button type="submit" disabled={busy}>
        {brand ? "Save brand" : "Create brand"}
      </Button>
    </form>
  );
}
