# Dolaba — Architecture & Implementation Notes

This document records how the repository implements the [v1.0 spec](LAMMA-spec-v1.md),
and every place where the implementation adds to, or interprets, the spec.

## 1. Shape

Modular monolith (spec §6.2). One FastAPI app, one PostgreSQL database, with modules
separated by package, not by service:

| Spec module          | Package                                   |
|----------------------|-------------------------------------------|
| Brand Management     | `app/models/brands.py`, `app/api/v1/brands.py` |
| Product Catalog      | `app/models/catalog.py`, `app/api/v1/products.py`, `categories.py` |
| Search & Discovery   | `app/api/v1/search.py` (PostgreSQL first; Meilisearch when benchmarks justify) |
| Product Comparison   | `app/api/v1/compare.py`                   |
| Data Collection      | `app/collectors/`, `app/models/collection.py` |
| Data Normalization   | `app/normalization/`                      |
| Data Quality         | `app/models/quality.py`                   |
| Analytics            | `app/models/analytics.py`, `app/api/v1/clicks.py` |
| Identity & Access    | not yet — arrives with the admin dashboard (Phase 4) |

Workers (Celery + Redis) will import the same `app` package so collectors, normalizers
and models are shared code, deployed as a separate process.

## 2. Schema decisions beyond the spec

The spec tables (§5.2) are implemented as written. The following additions close gaps
that the spec's own rules (§5.5, §9 "Product Accuracy") require:

| Addition | Why |
|---|---|
| `brands.name_ar`, `brands.selling_countries CHAR(2)[]`, `brands.deleted_at` | Bilingual brand names; "separate brand country from selling country" (§2.3, §5.1); soft delete. |
| `brand_sources.platform`, `adapter`, `refresh_interval_minutes`, `is_active`, `created_at` | Source assessment (§7.2 stage 3), adapter selection (stage 4), configurable schedules (stage 11). |
| `categories.sort_order`, `created_at` | Admin-configurable taxonomy ordering. |
| `products.deleted_at` | Soft delete for historical integrity. |
| `product_sources.raw_payload JSONB`, `canonical_url`, `first_seen_at` | "Preserve source data separately from normalized data" (§5.5 rule 5); dedup by canonical URL (§7.2 stage 7). |
| `product_variants.product_source_id`, `original_price`, `raw_color`, `last_checked_at` | Price belongs to a specific source; "original price when verified"; preserve raw value; freshness so a stale price is never shown as live (§9). |
| `price_history.product_source_id`, `original_price` | Spec ER diagram links price history to product sources. Append-only — never updated (§5.5 rule 4). |
| `attribute_options` table (with `synonyms TEXT[]`) | Materials dictionary (§10 Phase 1 "seed materials dictionaries") and any other enum attribute, bilingual. |
| `attributes.code`, `product_attribute_values.raw_value`, `option_id` | Stable code for programmatic access; preserve original value. |
| `colors.synonyms TEXT[]` | Normalization "Black / Jet Black / Noir → Black" lives in data, editable from admin. |
| `outbound_clicks.source_page`, `campaign JSONB`, `product_source_id`, `destination_url` | §3.8 requires source page and campaign parameters. |
| `crawl_jobs.attempt`, `parent_job_id`, `created_at` | Bounded retries, no infinite loops (§7.4). |

Status-like fields use `VARCHAR` + `CHECK` constraints rather than PostgreSQL `ENUM`
types: adding a value is a one-line migration instead of an `ALTER TYPE` dance.

`product_attribute_values.source_id`, `product_images.source_id` and
`crawl_jobs.source_id` reference `brand_sources` (the collection source).

## 3. Accuracy rules enforced in code

- Missing attributes stay `NULL`; the API returns `null`, never a default (§5.5 rule 6).
- Comparison returns `{"known": false}` for missing values, distinct from a real `false`/`0` (§3.6).
- Every price returned carries `last_checked_at`; the API marks a price `stale` once it is
  older than `DOLABA_PRICE_STALE_AFTER_HOURS` (default 72) (§9).
- Attribute values below `confidence 0.5` with `verification_status = extracted` are
  returned flagged `unverified` (§7.2 stage 8).

## 4. Visual search (spec §13 Phase 3 — "AI visual product search", stage 1)

- **Model:** open_clip `hf-hub:Marqo/marqo-fashionSigLIP` (768-d), self-hosted on CPU —
  no per-request cost, and user photos never leave our servers. ~260 ms per image on CPU.
- **Storage:** `product_image_embeddings` (pgvector `vector(768)`), one row per
  (image, model) so a model change re-embeds side by side. HNSW cosine index for future
  unfiltered search; today's query is an exact scan over the *filtered* product set, which
  is always correct and fast to ~100k images.
- **Query:** `POST /api/v1/search/image` + every `/products` filter as query params.
  The optional material reuses the existing filter, so low-confidence materials are never
  used to narrow results. Ranking = best image per product by cosine similarity.
- **Privacy:** uploads are decoded in memory and never stored; pixels are copied into a new
  image so EXIF/GPS is dropped server-side, and the browser re-encodes the crop before
  upload so metadata never leaves the phone.
- **Image rights:** only images with a documented usage basis are downloaded/embedded
  (spec §5.5 rule 8).
- **Failure isolation:** if the model can't load (missing extra, out of memory), only image
  search returns 503; the rest of the API keeps working.
- **Not yet:** attribute detection from the photo (stage 2), automatic item detection in
  busy photos, re-embedding when a product image changes behind the same URL, rate
  limiting on the upload endpoint.

## 5. Conventions

- Python: ruff (lint + format), type hints everywhere, SQLAlchemy 2.0 typed ORM.
- TypeScript: strict mode, ESLint (Next.js config).
- Migrations: Alembic, one migration per change; never edit an applied migration.
- Money: `Decimal` in Python, `NUMERIC(12,2)` in SQL, string in JSON.
- Time: always timezone-aware UTC (`TIMESTAMPTZ`).
- IDs: UUIDv4 generated in the application.
- Branches: `main` protected; feature branches `feat/…`, `fix/…`; PRs require CI.
