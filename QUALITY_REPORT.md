# Quality Report — Wardrobe / دولاب

> Pre-project quality gate. One file, one dated section per gate.
> Labels: **Verified** (tested or measured here) · **Assumed** (read from code, not exercised) · **Recommended** · **Untested**.

## الملخص بالعربي (آخر تحديث: 2026-11-30، قبل الرفع على GitHub)

- **فحص Gate 3 قبل الرفع عدّى، ومفيش أي حاجة بتتعارض مع شغل الموقع.**
  - 256 test ناجحين.
  - `next build` نجح.
  - npm: 0 ثغرات.
  - مفيش أسرار ولا بيانات شخصية في الـ repo ولا في الـ history.
  - شاشة البحث بالصورة نضيفة في فحص axe على 390 و1440، ومفيش حاجة أعرض من الشاشة.
- **اتصلح في الفحص:** التغييرات اللي بتتعمل من سطر الأوامر كانت بتظهر في الـ Audit على إنها "deleted user"، وبقت "system / deleted user".
- **اللي يتعارض مع النشر (مش مع الكود):**
  - `wardrobe.multiversewebsite.com` على Hostinger shared hosting مش هيشغّل الموقع، لأنه محتاج Python وNode شغالين على طول وPostgreSQL وحوالي 2GB RAM.
  - الحل: VPS، والـ subdomain يشاور عليه من الـ DNS.
- **Python المحلي** لسه 3.10، وعليه Pillow قديمة، ودي للتطوير بس. السيرفر لازم يكون 3.11 أو أحدث.

---

## 2026-11-30 · Home page photos replaced with real, licensed photographs

### Why
The editorial images looked AI-made because they were.
- The Pinterest "model" originals are themselves AI images. One carries "/prompt" and "промт в описании"; others are a fake Vogue cover and a fake store mockup.
- The site's group scenes were composited from them.
- None had a commercial licence, and they were in a public repo.

### Change
- **Hero and About collage:** Unsplash photos (Unsplash License: free commercial use, no permission needed).
  - Credits in the footer.
  - Ids in `frontend/src/lib/editorialPhotos.ts`.
  - Served from Unsplash's image CDN, resized per screen.
  - `preconnect` and `preload` for the hero.
- **"Featured products" banner:** now shows the brands' own product photos, 4 different brands, excluding the picks shown just below.
  - Updates itself with the catalogue.
  - **Owner action:** get the brands' consent for promotional use.
- **Removed:** the 13 old files in `frontend/public/hero/`.
- **Phones:** the hero photo now starts below the header in a 4:3 frame, so faces aren't covered.

### Verification

| Check | Result |
|---|---|
| axe on `/ar` at 390 and 1440 | 0 violations |
| Overflow at 390/768/1440 | none; no broken images |
| `tsc`, `eslint`, `next build` | clean |
| Hero image weight (390 px) | 86 KB (was 136 KB) |
| Mobile LCP, production build, same throttling as Phase A (CPU ×4, 1.6 Mbps, 150 ms) | **≈ 5.0 s first visit / 1.8 s repeat** (was 1.6 / 1.5 s) |

### Owner decision (2026-12-01): previous hero image restored
- The hero is back to the previous image (`wardrobe-hero`) with its original layout, at the owner's request.
- New smaller copies: 480 px (7 KB) and 640 px (11 KB) for phones, added to the srcset and preload.
- The About section and the Featured banner keep the real photos.
- **Residual risk (owner accepted):** the hero image is AI-generated from the Pinterest images and has no commercial licence. Replace it before launch.
- **Measured** (production, 390 px, same throttling, 5 cold runs): LCP **2.4 / 2.5 / 2.7 / 2.8 / 2.9 s**. Variation follows server TTFB (443–1187 ms); the 7 KB hero no longer limits LCP.

### PERF-06: home page speed after the catalogue grew (Fixed, 2026-12-01)

**Diagnosis:**
- The first reading (server 1.5 s, LCP ≈ 5 s) was taken while the machine was still busy with the production build.
- Repeated steady-state readings put the server render at 230–590 ms.
- Inside `/api/v1/home`, the 37 SQL queries take 98 ms in total (the slowest is 6 ms); the rest is building product cards in Python.
- The page made **7 API calls** (6 in parallel, then a second round for each featured brand), all queued in the single API process.
- On phones, the hero downloaded at 900 px wide.

**Changes:**
- `/api/v1/home` now also returns `stats` (products, brands, on-sale counts) and `featured_brand_details`. The page needs **2 calls instead of 7**: `/home` and `/categories`.
- The old calls remain only as a fallback when an older API lacks the new fields. This was verified: new frontend against the old API gave a 200 with correct counts, instead of the 500 it gave before this guard.
- The hero gains 480 and 640 px versions: **35 KB AVIF on a 390 px phone**, down from 88 KB.

**Result** (production build, 390 px, CPU ×4, 1.6 Mbps / 150 ms, cache off, 5 cold runs):

| | LCP |
|---|---|
| Before | ≈ 5.0 s, then 3.1–3.5 s in steady state |
| After | **2.3 / 2.4 / 2.5 / 2.8 / 3.5 s** (median ≈ 2.5 s); the 3.5 s run had a server hiccup (TTFB 1.26 s). Page TTFB unthrottled 0.30–0.50 s. |

**Remaining gap to Phase A (1.6 s):** mostly the extra connection to images.unsplash.com (≈ 0.5 s at 150 ms latency, even with `preconnect`).
- Self-hosting the 3 photos removes it. This needs the owner's go-ahead to download them.

**Tests:** new `test_home_carries_counts_and_featured_brands` checks the counts against `/products` and `/brands`. 264 tests in total.

---

## 2026-11-30 · Gate 2: monetization tools (sponsored label, discount code, UTM, brand report, legal pages)

### 1. Scope
- New public data (a `sponsored` flag on cards, a `discount` on the product page);
- an outbound redirect change (UTM tags);
- a new admin report endpoint and CSV;
- an admin brand form card;
- three public pages, including a form.

Doors touched: 4 (record access, through the report), 5 (admin routes), 6 (the form's abuse limits).

### 2. Findings

| ID | Severity | Evidence | Status |
|---|---|---|---|
| G2M-01 | Medium | Saving a sponsorship date failed in the audit log: a `date` value isn't JSON (caught by a new test). | **Fixed:** `_jsonable` handles `date`. |
| G2M-02 | Medium | The first report draft had a "Visitors" figure. The site sends no visitor id with store links, so it would always read 0 and mislead brands. | **Fixed:** removed. The report shows only measured numbers. |
| G2M-03 | Low | The discount box squeezed its text into a narrow column at 390 px. The copy button was 39 px at 768 (`min-h-11` scales with the root font). | **Fixed:** the text gets its own line; the button is a fixed 44 px. Measured at 360/390/768/1024/1440. |
| G2M-04 | Low (pre-existing) | Admin sidebar group titles at `white/35` failed contrast (3.19:1). Two CSV file inputs had no label. | **Fixed:** `white/60`, plus `aria-label`s. |
| G2M-05 | Low (pre-existing, Untested fix) | The header's Arabic word "دولاب" fails contrast for the first ~300 ms while it fades in (English pages, 390 px). Clean after the animation. | Open: cosmetic |

### 3. Controls (Verified by tests)
- **Sponsored label:** shown only when the brand's `sponsored_until` is today or later (Cairo time) **and** the card is in a curated spot (featured lists, staff pins). The same brand's organic listings carry no label (test `test_home_labels_only_curated_sponsored_products`).
- **Who can sponsor:** only admins can change a sponsorship (403 for editors). Every change is in the audit log.
- **UTM:** added once. A link that already carries `utm_source` is kept unchanged. The destination still comes only from the database, so there is no open redirect.
- **Report:** staff only (401 signed out). The month is validated (422 for `2025-13`). Cairo month edges were tested with fixed dates (00:10 on the 1st, 23:50 on the 31st, 00:05 the next month).
- **For-brands form:** reuses `/api/v1/contact` with its existing limits (5 per hour per IP, honeypot). The send button is never silently disabled; missing fields are marked and the first one is focused.
- **Privacy text** matches the code: photo uploads not stored; click records without name or IP; Fit ID and cart kept on the device; order data shared with the brand; Paymob handles cards; no tracking cookies.

### 4. Verification

| Check | Result |
|---|---|
| `pytest -q` | **263 passed** (7 new in `test_partnership.py`) |
| `ruff`, `tsc`, `eslint`, `next typegen` | clean |
| axe (wcag2a/aa), after animations | 0 violations on: `/ar` and `/en/for-brands`, `/ar/privacy`, `/en/terms` at 390 and 1440; the product page with the code; admin Brand reports, the brand page and Audit |
| Horizontal overflow | none (same pages, plus the product page at 360/768/1024) |
| Live data | home: 1 of 4 featured products labelled (the sponsored brand only); report for MAVIN: 4 store visits in Nov 2026; CSV opens with a BOM |
| End to end | the For-brands form sent a request that arrived in Requests as `brand_listing` with the store and phone |
| Clean-up | brand settings restored, temporary admin and test request deleted |
| Screenshots | `docs/quality/partnership-*.png` (local only) |

### 5. Remaining
- Legal pages are a plain-language draft. Have them reviewed before launch.
- Prices for paid placement are the owner's decision; the pages show none.
- Visitor analytics (Umami) once a server exists.

---

## 2026-11-30 · Gate 3 re-check before the public GitHub push

### 1. Scope
Everything changed since the Phase B section:
- photo search: `services/visual_search.py`, the evaluation script, and the suggestion chip in `ImageSearch.tsx`;
- the catalogue command line (`app/catalog_cli.py`), the category dictionary and the new categories;
- the bulk publish;
- the git repository prepared for a public push.

Plus the deploy target named by the owner: `wardrobe.multiversewebsite.com`.

### 2. Findings

| ID | Category | Severity | Evidence | Status |
|---|---|---|---|---|
| G3B-01 | Audit log | Low | Rows written by `catalog_cli` (no user) showed as "deleted user" on the Audit page. | **Fixed:** the label now reads "system / deleted user"; the DB can't tell the two cases apart (FK `SET NULL`). |
| G3B-02 | Performance hygiene | Low | The index path set `enable_seqscan = off` for the rest of the request transaction. | **Fixed:** reset to `on` after ranking; image search tests 11/11. |
| G3B-03 | Deploy fit | High (for launch) | `multiversewebsite.com` and `nodra.` sit on Hostinger shared hosting (`platform: hostinger`, `x-powered-by: PHP/8.3`). The site needs long-running Python + Node, PostgreSQL with pgvector and about 2 GB RAM. The subdomain doesn't resolve yet. | **Open:** owner decision (VPS recommended; the subdomain only needs a DNS A record). |
| G3B-04 | Domain | Info | `multiversewebsites.com` (with an s) does not resolve; the real domain is `multiversewebsite.com`. | Noted |
| G3B-05 | Public repo | Low | The repo has no LICENSE, so by default all rights are reserved. | Owner decision |
| DEP-01 | Dependencies | Medium (local dev only) | pip-audit unchanged: Pillow 42, filelock 17, soupsieve 3, dnspython 2 on the local Python 3.10. The server installs fixed versions (Python ≥ 3.11 enforced by `update.sh`). | Open on this PC |

### 3. Changes
`frontend/src/app/admin/(panel)/audit/page.tsx` (label) and `backend/app/services/visual_search.py` (reset). No new dependency, schema or infrastructure.

**Repo hygiene for the public push (Verified):**
- The credentials table moved to `CREDENTIALS.local.md`, which is git-ignored.
- Never committed: `.env`, store photos and uploads (`backend/media/*` except demo), import files, evaluation output, the Excel file, test photos, quality screenshots and tool folders.
- The repo stores LF line endings (`* text=auto`).

### 4. Verification

| Check | Result |
|---|---|
| `pytest -q` | **256 passed** |
| `ruff check`, `tsc --noEmit`, `eslint src` | clean |
| `next build` (API running) | success; static admin pages, dynamic product/brand pages |
| `npm audit` (all and `--omit=dev`) | 0 vulnerabilities |
| Secret scan of `git log -p --all` | 0 hits (private keys, AWS/Stripe/GitHub/Slack/Google keys, JWTs, the old admin password). `gitleaks` is not installed and was not downloaded. |
| Personal data in tracked files | none (only fake test phone numbers) |
| axe-core 4.14.1, photo search results (suggestion state and filtered state) at 390 and 1440 | **0 violations**; no horizontal overflow; chip and ✕ are 44 × 44 px |
| Browser source maps | off (Next.js default; no `productionBrowserSourceMaps`) |

### 5. Not applicable
- `composer audit` and `php artisan route:list`: not a PHP project.
- Lighthouse re-run: no performance-relevant frontend change since Phase A; the photo-search change was measured with its own benchmark (see README).

### 6. Remaining
- G3B-03 hosting decision, then the server checklist in the README (VPS, DNS A record for `wardrobe`, certbot).
- Admin password on the server.
- Price refresh for the 6 stores that answered 429.
- Real-phone check after deploy.

---

## 2026-11-30 · Phase B (deploy readiness) — Gate 3 re-check

### 1. Scope
Everything in Phase B that can be built and proven without the real server:
- least-privilege DB roles;
- private ports;
- production startup guards;
- a readiness probe;
- the deploy files (nginx, systemd, env template, update script);
- backup and restore;
- dependency and secret scans.

All of it was exercised against the local PostgreSQL 16 container. The real VPS, the domain and TLS are not available yet.

### 2. Findings status

| ID | Was | Now | Evidence |
|---|---|---|---|
| SEC-01 | High | **Fixed (Verified locally)** | `deploy/postgres/create_roles.sql` creates two roles. `wardrobe_owner` (NOSUPERUSER) owns the tables and runs migrations. `wardrobe_app` gets row access only, plus default privileges for future tables. Checked as `wardrobe_app` on a restored copy: `CREATE TABLE` → *permission denied for schema public*; `DROP TABLE` and `ALTER TABLE` → *must be owner*; `CREATE DATABASE` → denied; `alembic downgrade` → *InsufficientPrivilege*. As `wardrobe_owner`: `alembic downgrade -1` then `upgrade head` OK. The API in production mode as `wardrobe_app` passed every check: `/ready` 200, home 200, products, outbound click insert (302), admin login 200, layout save 200 (with audit row), logout 204, old cookie 401. New `DOLABA_MIGRATION_DATABASE_URL` (Alembic only). In production the API **refuses to start** when connected as a superuser (Verified). |
| SEC-02 | Medium | **Fixed (Verified)** | docker-compose binds Postgres, Redis and Meilisearch to `127.0.0.1`; `docker compose ps` shows `127.0.0.1:5432` and `127.0.0.1:6379`. Postgres password from `DOLABA_POSTGRES_PASSWORD` (dev default kept). The server guide uses native Postgres (localhost by default) and ufw. |
| SEC-03 | Medium | **Fixed in config (Assumed until deployed)** | `deploy/nginx/wardrobe.conf` sets `X-Forwarded-For $remote_addr` and routes `/api/` straight to uvicorn. The systemd unit runs uvicorn with `--proxy-headers --forwarded-allow-ips 127.0.0.1`. nginx adds `limit_req` on login (10/min) and on `/api/` (20 r/s). Server-side Next.js fetches now go to the API directly (`DOLABA_API_PROXY`), so they aren't counted against visitors. |
| SEC-10 | High | **Owner action** | Change or create the admin password with `admin_cli` on the server. The README has the step. |
| SEC-11 | Medium | **Fixed in code (Verified)** | `production_problems()` lists every unsafe value, and the API refuses to start in production: secret key under 32 characters or the dev default, `COOKIE_SECURE` false, `ALLOW_PRIVATE_FETCH` true, a non-https site/API/media URL, or localhost/`*` in CORS. 7 parametrized tests plus a live check. HSTS (1 year) and the http→https redirect are in the nginx file. TLS via certbot (Untested; needs the domain). |
| PERF-04 | Medium | **Fixed (Assumed until deployed)** | New `GET /ready`: 200 only when the DB answers and `alembic_version` equals the code's head, else 503 (2 tests). The systemd `ExecStartPost` waits for `/ready` (up to 4 min for model loading), with `Restart=always` and hardening (`ProtectSystem=strict`, writable media/cache only). One API worker by design (model RAM, in-memory limits). The nightly refresh takes a PostgreSQL advisory lock, so a second process can't start it twice (1 test). |
| New: OPS-01 backups | — | **Fixed (Verified locally)** | `backup.sh`: `pg_dump -Fc`, test-read with `pg_restore --list` before it counts, media tarball checked with `gzip -t`, 14-day rotation, `umask 077`, optional rclone off-site copy. Nightly systemd timer (05:00 Cairo). `restore.sh`: refuses a non-empty target and skips extension entries (they need a superuser). **Restore drill:** a 2.0 MB dump restored as `wardrobe_owner` into a fresh DB; counts identical to the source (products 505, brands 14, images 2857, prices 6306, users 2, settings 3). A second restore into the same DB was refused. |
| New: DEP-01 | Medium | **Fixed for the server; open on this PC** | pip-audit (113 pinned packages): **Pillow 12.3.0 has 42 advisories** fixed in 13.0, plus filelock 4.1.0 (17), soupsieve 2.10 (3) and dnspython 2.8.0 (2). Every fix needs Python ≥ 3.11. `pyproject.toml` now requires the fixed versions on 3.11+, and `update.sh` refuses Python < 3.11. This PC runs 3.10.7, so the local venv keeps the old versions (dev only). `npm audit`: 0 vulnerabilities (all and prod). |
| New: SEC-12 secrets | — | **Clean** | Pattern scan (private keys, AWS/Stripe/GitHub/Slack/Google keys, JWTs, long literal secrets) over the source: 0 hits. `.env` is git-ignored. `gitleaks` wasn't installed and wasn't downloaded. This folder isn't a Git repo yet, so history scanning doesn't apply. |

### 3. Changes

**Backend:**
- `core/config.py`: `migration_database_url`, `production_problems()`, strict check in production.
- `alembic/env.py`: uses the owner URL and escapes `%`.
- `main.py`: superuser refusal in production; `/ready`.
- `services/sync.py`: advisory lock in `tick()`.
- `tests/conftest.py`: tests never use a migration URL.
- New `tests/test_deploy.py` (11 tests).
- `pyproject.toml`: security floors.

**Frontend:** `lib/api.ts`. Server-side fetches use `DOLABA_API_PROXY`; links keep `NEXT_PUBLIC_API_URL`.

**New `deploy/`:**
- `postgres/create_roles.sql`;
- `nginx/wardrobe.conf`;
- `systemd/wardrobe-{api,web,backup}.service`, `wardrobe-backup.timer`;
- `backup/backup.sh`, `backup/restore.sh`;
- `update.sh`;
- `env.production.example`.

**Other:** `docker-compose.yml` (localhost binds), `.env.example`, README (step-by-step server guide plus credentials rows).

### 4. Verification

| Check | Result |
|---|---|
| `pytest -q` | **250 passed** |
| `ruff check`, `tsc --noEmit`, `eslint src` | clean |
| Roles, restore drill, `wardrobe_app` smoke test (production mode, port 8001) | as in the table above; check DB, roles and temp files removed afterwards |
| `npm audit` / `pip-audit` | 0 / 4 packages (fixed on Python 3.11+) |
| Dev site after changes | `/ar` 200 (0.5 s), `/en/products` 200, `/ar/brands` 200, API `/ready` 200 |

### 5. Remaining
- **Needs the server (Untested):**
  - nginx + certbot + HSTS on the real domain;
  - systemd units on Ubuntu;
  - ufw;
  - rclone off-site copy;
  - a restore drill on the server;
  - LCP over the real network.
- **Owner:**
  - VPS (≥ 4 GB RAM) and domain;
  - admin password (SEC-10);
  - SMTP mailbox;
  - Paymob live keys;
  - UX-02.
- **Recommended:**
  - Python 3.12 on this PC too, so dev matches the server and gets the Pillow fixes;
  - CSP nonces;
  - Redis-backed limits if the API ever runs more than one process;
  - put the project in Git (private repo), then run gitleaks.

---

## 2026-11-30 · Phase A fixes (Gate 2: re-check of the changed doors)

### 1. Scope
Code fixes for every Phase A item, then retesting:
- the full backend suite;
- a production build (`next build` + `next start`, port 3200, API running);
- browser checks in Playwright/Chromium with the same throttling as Gate 3;
- an axe-core 4.14.1 scan of public and admin pages.

### 2. Findings status

| ID | Was | Now | Evidence (Verified unless marked) |
|---|---|---|---|
| PERF-01 | High | **Fixed** | Images above the fold on a phone: **136 KB** (dpr 1) / **323 KB** (dpr 3, touch); was about 9.7 MB for the page. Whole page scrolled on a real-phone profile: **1.51 MB, 22 images, largest 251 KB**; was about 9.7 MB with the largest at 855 KB. |
| PERF-02 | High | **Fixed** | LCP under the same conditions as before (390 px, CPU ×4, 1.6 Mbps / 150 ms, cache off): **1616 ms** first visit, **1476 ms** repeat (was 7088 / 8232 ms). Real-phone profile (dpr 3, touch): **1516 / 1580 ms**. Desktop: 520 ms. CLS ≤ 0.037. |
| PERF-03 | Medium | **Improved** | Warm production TTFB 145–484 ms. The 1.8 s seen at Gate 3 was the first request after a cold start. Recommended: keep the server warm with a health check after deploys. |
| SEC-03 | Medium | **Mitigated in code; edge config pending** | New shared limiter `app/core/ratelimit.py`; a global cap on simultaneous photo embeddings that a spoofed address cannot dodge. A client-supplied `X-Forwarded-For` can still pick the per-client key until the reverse proxy overwrites it (Phase B; nginx line added to the README). |
| SEC-04 | Medium | **Fixed** | Photo search: 22 requests from one client → 20 × 200 then **429, 429**. At most 2 embeddings at once (503 "busy" beyond that, after a 10 s wait). Outfits 20/min, fit advice 60/min. Outbound clicks above 60/min still redirect but aren't recorded. |
| SEC-05 | Medium | **Fixed** | `curl -I :3200/ar` → `Content-Security-Policy` (`frame-ancestors 'none'`, `object-src 'none'`, `connect-src 'self'` …), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`; no `X-Powered-By`. API: `nosniff`, `DENY`, `Referrer-Policy`, and `Cache-Control: no-store` on admin routes. **0 CSP violations** on 11 public pages + 15 admin pages; photo search upload works under the CSP (12 results). `script-src` keeps `'unsafe-inline'` (Next.js inline scripts) until nonces are added (Recommended). HSTS belongs on the HTTPS proxy (Phase B). |
| SEC-06 | Medium | **Fixed** | `users.session_version` (migration `d4a8e2c6f913`), checked on every request. Bumped by logout (all devices), admin password/role/active changes and `admin_cli reset-password`. Tests: a copied cookie stops working after logout and after a password change; old tokens without a version still work as version 0. |
| SEC-07 | Medium | **Fixed** | `app/core/netguard.py` checks every request and redirect hop after DNS resolution. Covers the collector (`PoliteClient` event hook), the browser-rendered reader (route abort), the logo finder and brand webhooks. 13 tests: 127.0.0.1, localhost, 10/8, 192.168/16, 169.254.169.254, ::1, IPv4-mapped IPv6, non-http schemes, a public name resolving to a private IP, and a redirect to an internal host. Opt-out for local testing only: `DOLABA_ALLOW_PRIVATE_FETCH`. |
| SEC-08 | Low | **Fixed** | With `DOLABA_ENV=production`: `/docs` → 404, `/openapi.json` → 404 (TestClient). Still on in development. |
| SEC-09 | Low | **Fixed** | `secrets.compare_digest` for order tokens; a wrong token still → 404. |
| A11Y-01 | Medium | **Fixed** | `--warn` darkened to `#7a5c15`; sale panel grey `#5f5e5b`; footer and brand-card greys raised; hero/about label greys raised; the faded band tile is ≥ 3:1 (large text). |
| A11Y-02 | Medium | **Fixed** | Availability filter labelled. Also labelled unlabelled admin selects (products, brands, categories, requests, quality, collection jobs, users). |
| A11Y-03 | Medium | **Fixed** | At 390 px no target under 40 px on 9 public pages. Checked: header menu, search buttons (field height raised so the button fits inside), hero chips, gallery dots, breadcrumbs, brand link, Fit ID link, logo. |
| A11Y-04 | Low | **Fixed** | Logo link name = visible text; "EN" link name contains "EN". |
| UX-01 | Low | **Fixed** | `/robots.txt` (disallows `/admin`, `/api/`, cart, checkout) and `/sitemap.xml` (61 URLs in Arabic, with English alternates) return 200. Set `DOLABA_SITE_URL` in production. |
| UX-03 | Low | **Fixed** | `lib/api.ts` swallowed Next.js's internal "dynamic rendering" signal in its `try/catch`, which could bake empty data into prerendered pages; it now calls `unstable_rethrow`. The production build now logs no API errors. |
| PERF-05 | Low | **Fixed** | Deleted unused `dolaba-hero.webp`, `base*.jpg`, `reveal*.jpg` (≈ 640 KB; `python -m app.seed.hero_images` can recreate the old ones). |
| New: UI-01 | Low | **Fixed** | Found in passing: Tailwind read `rounded-l` / `rounded-s` as "left side" / "start side" only, so product photos (gallery, image search, brands grid) had two sharp corners. Replaced with the radius tokens; all four corners now 34.7 px. |
| New: A11Y-05 | Medium | **Fixed** | Found by the first admin scan: a list with invalid children (Categories), and table/log scroll areas not reachable by keyboard (Audit, Collection jobs, product gallery strip). |
| SEC-01, SEC-02, SEC-10, SEC-11, PERF-04 | — | **Open (Phase B)** | Unchanged: they need the server / owner (see the Phase B list in the 2026-11-29 section). |
| UX-02 | Low | Owner decision | Unchanged. |

### 3. Changes

**Backend:**
- New modules:
  - `app/core/ratelimit.py` (limiter + concurrency cap);
  - `app/core/netguard.py` (SSRF guard).
- Changed files:
  - `api/v1/image_search.py`, `api/v1/style.py`, `api/v1/outbound.py` (limits);
  - `main.py` (headers, docs off outside development);
  - `api/v1/orders.py` (`compare_digest`);
  - `core/security.py`, `api/admin/deps.py`, `api/admin/auth.py`, `api/admin/ops.py`, `admin_cli.py`, `models/identity.py` (session version);
  - `collectors/http.py`, `collectors/rendered.py`, `services/orders.py` (SSRF guard);
  - `core/config.py` (`allow_private_fetch`).
- Migration `20261129_d4a8e2c6f913_user_session_version.py`: one integer column, default 0; applied locally.

**Frontend:**
- `next.config.ts` (security headers, `poweredByHeader: false`).
- `lib/api.ts` (`imgSrc(url, width)`, `imgSet`, `unstable_rethrow`).
- Image sizing:
  - `ProductCard.tsx` (sized `src`/`srcset`, hover image sized and hidden on touch);
  - `Gallery.tsx` (sized images, keyboard-reachable strip, 44 px dots);
  - cart, checkout and outfit thumbnails.
- Home page: hero/featured/about `srcset` + hero preload, no eager product photos.
- New `app/robots.ts` and `app/sitemap.ts`.
- Accessibility fixes in `Header.tsx`, `SearchBox.tsx`, `Footer.tsx`, `Filters.tsx`, product page, `globals.css` (`--warn`, hover image on touch) and several admin pages.

**Assets:**
- New resized copies in `public/hero/`: `*-900`, `*-1200`, `*-600`, and a `*-1672` copy re-encoded at q78 (originals kept).
- 5 unused files deleted.

**Tests:**
- `test_ratelimit.py` (2), `test_sessions.py` (3), `test_netguard.py` (13).
- `conftest.py` resets the limiters before every test.

**Docs:**
- README security/speed section with the nginx `X-Forwarded-For` line.
- `.env.example`: `DOLABA_ALLOW_PRIVATE_FETCH`, `DOLABA_SITE_URL`, production notes.

**Tooling:** the local launch config keeps the `web-prod` entry (port 3200).

**No new dependencies.**

### 4. Verification

| Check | Result |
|---|---|
| `pytest -q` (DB `dolaba_test`) | **239 passed** |
| `tsc --noEmit`, `eslint src`, `ruff check` | clean |
| `next build` (API running) | success, no API errors |
| axe-core, wcag2a/aa + 21a/aa | **37/37 pages, 0 violations**: 11 public pages at 1440 and 390 + 15 admin pages |
| CSP console errors | 0 (same 37 pages) |
| Horizontal overflow | **0 / 45** (9 public pages × 360/390/768/1024/1440) |
| Touch targets < 40 px at 390 | **0** on 9 public pages |
| Photo search end to end (upload → results) | works, 12 results |
| Photo search limit | 20 × 200, then 429 |
| Wrong order token | 404 |
| Screenshots | `docs/quality/home-*.png`, `docs/quality/product-*.png` (390/768/1024/1440) |

### 5. Remaining (Untested / Phase B)
- **Phase B** (needs the server or the owner):
  - SEC-01: least-privilege DB role.
  - SEC-02: bind Postgres/Redis to localhost, strong passwords.
  - SEC-03 edge part: nginx overwrites `X-Forwarded-For`.
  - SEC-11: production env values, HTTPS + HSTS.
  - SEC-10: change the admin password before launch.
  - Process manager with readiness checks (PERF-04).
  - Backups + one tested restore.
  - Run `pip-audit` and `gitleaks` once in Git.
- **Untested:**
  - INP;
  - a real phone over the LAN address;
  - screen readers;
  - `prefers-reduced-motion`;
  - the Paymob sandbox round trip;
  - backup/restore.
- **Recommended:**
  - CSP nonces to drop `'unsafe-inline'`;
  - move rate limits to Redis when running more than one API process.

---

## 2026-11-29 · Gate 1 (Kickoff, existing codebase) + Gate 3 (Pre-launch)

### 1. Scope

**Inspected:**
- Backend `backend/app` (FastAPI): 77 admin routes, 19 public routes, auth, orders/payments, uploads, collectors, logo fetcher.
- Frontend `frontend/src` (Next.js 16, App Router): public site and admin.
- `docker-compose.yml`, `.env` (key names only), `.gitignore`.

**Environments:**
- Local Windows 11 machine.
- API: uvicorn on `:8000`.
- Production frontend build (`next build` + `next start`) on `:3200`.
- PostgreSQL 16 + pgvector in Docker.

**Not inspected:**
- Production hosting (none yet).
- Git history (the folder is not a Git repository).
- A real phone.

### 2. Gate 1: project profile

| Item | Value |
|---|---|
| Stack | FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL 16/pgvector · Next.js 16 (React 19, Tailwind 4) · open_clip FashionSigLIP for photo search · Paymob for cards. The owner approved this stack instead of the default Laravel/React/MySQL one. |
| Pattern | Layered API (routers → services → models) + server-rendered React pages. |
| Critical data | Customer orders (name, phone, address, email), admin accounts (Argon2id hashes), Paymob keys (Fernet-encrypted in DB), brand webhook secrets, catalogue data. |
| Trust boundaries | Browser → Next.js server (proxy `/api/*`, `/media/*`) → FastAPI → PostgreSQL. FastAPI → brand websites (collector, logo finder). FastAPI ↔ Paymob (API + signed webhook). FastAPI → brands (email / signed webhook). |
| Roles | admin, editor, viewer (staff only). Shoppers have no accounts: orders are reached by order number + random token. |
| Core journeys | Search (text / photo) → product → buy on the store or "Buy on Wardrobe" → cart (One Order) → Paymob / cash on delivery. Fit ID, Build my outfit. Admin: import brands, review products, prices & stock, orders, home layout, product order, logos. |

**Threat model: the seven doors**

| Door | Applies? | Why |
|---|---|---|
| 1 Browser-exposed assets | Yes | Server-rendered pages + JS bundles; one `NEXT_PUBLIC_API_URL` (URL only, not secret). |
| 2 Credentials | Yes | `.env`, Paymob keys, SMTP, admin password in README by owner policy. |
| 3 Database exposure | Yes | Postgres in Docker, published port. |
| 4 Record ownership | Partly | No shopper accounts; orders protected by a random token. Staff see all records by design. |
| 5 Admin routes | Yes | 77 admin endpoints. |
| 6 Abuse and limits | Yes | Login, contact, orders, CPU-heavy photo search. |
| 7 Payments and webhooks | Yes | Paymob card payments, brand webhooks. |

**Performance budgets (targets, not measurements):**
- LCP < 2.5 s on mobile.
- INP < 200 ms.
- CLS < 0.1.
- Home page images < 1.5 MB on mobile.
- Public API p95 < 300 ms.
- Photo search < 2 s.

**Design direction (owner-confirmed):**
- Lumora-style public site: Onest + Readex Pro, warm light-beige ground, one burnt-orange accent, motion on scroll.
- Photo search is the primary action.
- Desktop-first, but it must work at 360/390.
- Owner rules: modals centred with a dim backdrop, footer developer credit, no AI attribution anywhere.

**Test plan (existing):**
- 221 pytest tests on a separate `dolaba_test` database (guarded against the real DB).
- `tsc`, `eslint`.
- Browser checks at 360/390/768/1024/1440.
- Recommended additions:
  - rate-limit tests behind a proxy;
  - an axe scan in CI;
  - a Lighthouse budget check.

### 3. Findings

| ID | Category | Severity | Evidence | Component | Impact | Status |
|---|---|---|---|---|---|---|
| PERF-01 | Performance | **High** | **Verified:** home at 390 px downloaded ~9.7 MB of images (31 image requests, 29 from store CDNs). Largest: 855 KB, 681 KB, 619 KB. Natural size 3456×5184 shown at 265 px. | `ProductCard`, product images from store URLs | Very slow on mobile data; costs shoppers money. | Open |
| PERF-02 | Performance | **High** | **Verified** (Playwright, CPU ×4, 1.6 Mbps / 150 ms, cache off): LCP **7.1 s** first visit, **8.2 s** repeat; FCP 2.4 s / 1.8 s; CLS 0.036 / 0.016. LCP element = hero `wardrobe-hero.webp`. Desktop unthrottled: LCP 2.3 s. | Home page | Fails the 2.5 s target by about 3×. | Open |
| SEC-01 | Door 3 | **High** (production) | **Verified:** `select rolsuper from pg_roles where rolname=current_user` returns `dolaba, super=True, createrole=True, createdb=True`. | `DOLABA_DATABASE_URL`, docker-compose | Any SQL-level bug becomes full database control. | Open (fix at deploy) |
| SEC-02 | Door 3 | Medium (dev) / High if deployed like this | **Verified:** `docker port` shows `5432 -> 0.0.0.0:5432` and `[::]:5432`. Redis is published on `6379` with no password. The compose file uses a simple default DB password. | `docker-compose.yml` | Anyone on the same Wi-Fi/LAN can try to log in to the DB and read or write Redis. | Open |
| SEC-03 | Door 6 | Medium | **Verified:** 11 failed orders with `X-Forwarded-For: 203.0.113.7` → the 11th returned **429**; the next request with `203.0.113.8` → **404** (limit bypassed). Next.js sets the header only when the client did not send one (`??=` in `base-server.js`), and uvicorn trusts it from 127.0.0.1. Limits are also in-process only. | `api/v1/orders.py`, `contact.py`, `admin/auth.py`, Next proxy | Order, contact and login limits can be bypassed by changing a header. | Open |
| SEC-04 | Door 6 | Medium | **Verified:** 25 photo searches in a row → all `200`; each takes about **1.06 s** of server CPU. No limit on `/outfits`, `/fit/recommend` or `/out/{id}` (click log). | `api/v1/image_search.py`, `style.py`, `outbound.py` | One client can keep the server busy (DoS) or inflate click statistics. | Open |
| SEC-05 | General controls | Medium | **Verified:** site response headers have no CSP, `X-Frame-Options`/`frame-ancestors`, `X-Content-Type-Options` or `Referrer-Policy`, and they include `X-Powered-By: Next.js`. The API sends only `server: uvicorn`. HSTS belongs on the HTTPS proxy. | `next.config.ts`, `main.py` | Clickjacking of the admin; weaker protection against injected scripts. | Open |
| SEC-06 | General controls | Medium | **Assumed** (code): logout only deletes the cookie; the JWT stays valid for 12 h. A password change or reset does not invalidate existing sessions (deactivating a user does). | `core/security.py`, `admin/auth.py` | A stolen admin cookie keeps working after logout or a password change. | Open |
| SEC-07 | General controls (SSRF) | Medium | **Assumed** (code): `PoliteClient` (collector, Detect, logo finder) fetches any http(s) URL with no block on loopback, private or cloud-metadata addresses. Needs an editor account. | `collectors/http.py`, `services/brand_logo.py` | A compromised editor account can make the server read internal services. | Open |
| A11Y-01 | Accessibility | Medium | **Verified** (axe-core 4.14.1, WCAG 2.1 AA): `color-contrast` failures:<br>• On sale panel: grey `#6f6e6b` on `#f2e4d8` = 4.09, brand label `#8a6a1f` = 4.05 (26–40 nodes on home).<br>• Footer text `#787878` on `#0a0a0a` = 4.48, on every page. | `[locale]/page.tsx`, `Footer.tsx`, `ProductCard` | Hard to read for low-vision users. | Open |
| A11Y-02 | Accessibility | Medium | **Verified** (axe, impact "critical"): `select-name`: one filter `<select>` on `/ar/products` has no label. | `Filters.tsx` | Screen readers announce an unnamed control. | Open |
| A11Y-03 | Accessibility / responsive | Medium | **Verified** at 390 px: touch targets under 44 px:<br>• header menu button 34 px;<br>• search submit 30 px;<br>• suggestion chips and "Build my outfit" / "Fit ID" chips 32 px;<br>• product gallery thumbnails 26 px;<br>• breadcrumbs 18 px. | Header, hero panel, `Gallery`, breadcrumbs | Mis-taps on phones. | Open |
| PERF-03 | Performance | Medium | **Verified:** first request to `/ar` on the production build: TTFB 1.8 s (desktop); warm requests 0.64 s for 168 KB of HTML. Public API: home 0.15 s, products 0.08 s, search 0.08 s, categories 0.01 s. | Home server render | Slow first byte, especially after deploys or cache expiry. | Open |
| A11Y-04 | Accessibility | Low | **Verified** (axe): `label-content-name-mismatch`: the "EN" link has `aria-label="English"`; the logo link has `aria-label="Wardrobe"` while its visible text is "Wardrobe دولاب". | `Header.tsx`, home About links | Voice-control users can't say the visible text. | Open |
| SEC-08 | General controls | Low | **Verified:** `/docs`, `/redoc`, `/openapi.json` return 200. | `main.py` | Maps the whole API for attackers. | Open |
| SEC-09 | Door 4 | Low | **Assumed:** order token compared with `!=` instead of a constant-time compare. The token is 24 random bytes (`secrets.token_urlsafe(24)`). | `api/v1/orders.py` | Theoretical timing leak; practically very hard to exploit. | Open |
| SEC-10 | Door 2 | Low (accepted by owner policy) | **Verified:** `README.md` holds the local admin login (owner rule: README carries a credentials table). `.env` is git-ignored; README is not. | `README.md` | If README is published, the admin login leaks. | Accepted. Change the admin password before launch and keep README out of public repos and deploy packages. |
| SEC-11 | Door 2 | Low | **Verified:** `.env` has no `DOLABA_SECRET_KEY` (dev default in use) and `DOLABA_COOKIE_SECURE` is off. **Verified** (code): `get_settings()` refuses to start outside `development` with the dev key. | `.env`, `core/config.py` | Fine for local use; must be set for production. | Open (deploy) |
| PERF-04 | Performance | Low | **Verified:** API takes about 150 s to answer `/health` after start (vision model preload). The API exited with code 3 when the DB was down at start. | `main.py` lifespan | Slow or failed restarts without a process manager. | Open |
| PERF-05 | Performance / cleanup | Low | **Verified:** unused files in `public/hero` (`dolaba-hero.webp`, `base*.jpg`, `reveal*.jpg`, about 640 KB). Not downloaded by visitors. | `frontend/public/hero` | Repository weight only. | Open |
| UX-01 | UI/UX | Low | **Verified:** `/robots.txt` and `/sitemap.xml` return 404. | Frontend | Search engines get no crawl hints or sitemap. | Open |
| UX-02 | UI/UX | Low | Review signals from the watch-list:<br>• an eyebrow label with a dot on every section;<br>• a ✦ sparkle mark;<br>• 01–04 numbering on categories;<br>• a reveal animation on every section.<br>Most come from the owner-approved Lumora spec. | Public site | Can feel templated. | Owner decision |
| UX-03 | Build | Low | **Verified:** `next build` ran while the API was offline (ECONNREFUSED in the log). Statically generated pages (cart, fit-id, outfit, image search, checkout result) were prerendered without API data. | Build process | First visitors may see empty header data until revalidation. | Open (process) |

**Verified as working (no finding):**
- Every admin route except `login` and `logout` requires a signed-in staff user (script over 77 routes).
- No session → 401. A forged or unsigned JWT cookie → 401.
- State-changing admin requests need the `X-Dolaba-Admin` header (CSRF), and the cookie is `HttpOnly` + `SameSite=Strict`.
- Roles are enforced on the server (pytest).
- Login lockout after 5 failures per email+IP for 15 min; uniform timing for unknown emails; Argon2id hashing; 12-character minimum password.
- Paymob:
  - an unsigned webhook returns 401;
  - the paid amount is compared with the server total;
  - `mark_paid` is idempotent;
  - prices come from the database (the public API cannot set `unit_price`);
  - a size/colour must belong to the product (`create_order`).
- Order status needs number + random token; a wrong token returns 404.
- Uploads:
  - images decoded and re-encoded with Pillow;
  - size caps (8 MB photo search, 3 MB logos, CSV caps);
  - SVG uploads refused.
- SQL goes through the ORM / bound parameters; no f-string SQL found.
- `dangerouslySetInnerHTML` is used only for a static boot script (no user data).
- No production source maps in `.next/static`.
- Secret search of source (excluding `.env`): only fake test values (`egy_sk_test`) in tests.
- `npm audit`: 0 vulnerabilities (prod and dev).
- Visible keyboard focus (2 px outline) and a skip link; `lang`/`dir` set per locale.
- No horizontal overflow on 9 pages × 4 widths.

### 4. Verification (exact commands and results)

| Check | Command / tool | Result |
|---|---|---|
| Backend tests | `backend/.venv/Scripts/python -m pytest -q` (DB `dolaba_test`) | **221 passed** in 25.95 s |
| Types | `npx tsc --noEmit -p .` | clean |
| Lint | `npx eslint src` | clean |
| Production build | `npx next build` | success, 37 pages (see UX-03) |
| JS dependencies | `npm audit --omit=dev`, `npm audit` | 0 vulnerabilities |
| Python dependencies | `pip-audit` | **not run**: not installed (Untested) |
| Secret scan | `gitleaks detect` | **not run**: not installed, and not a Git repo. Manual regex search done instead (see above). |
| Admin route guard | script walking FastAPI routers for the `current_user` dependency | 75/77 protected; the other 2 are login/logout (by design) |
| Rate limit | `curl` ×11 with a fixed fake `X-Forwarded-For`, then a new value | 429 on the 11th, bypassed with a new value (SEC-03) |
| Photo search abuse | `curl` ×25 `POST /api/v1/search/image` | 25 × 200; 1.06 s each (SEC-04) |
| API latency | `curl -w %{time_total}` (warm, local) | home 0.147 s · products 0.076 s · categories 0.012 s · search 0.077 s |
| Web vitals | Playwright + Chrome DevTools Protocol, production build `:3200`, cache disabled | see PERF-02 table below |
| Accessibility | axe-core 4.14.1 (from `node_modules`), tags wcag2a/aa + wcag21a/aa, 9 pages at 1440 px after scrolling to reveal all content | see A11Y-01, 02, 04; `/admin/login` 0 violations |
| Responsive | Playwright, 9 pages × 390/768/1024/1440, `scrollWidth ≤ innerWidth` | 36/36 OK. Screenshots in `docs/quality/` (home and product page at all 4 widths). |

**PERF-02 measurements** (`/ar`, local machine):

| Run | FCP | LCP | CLS | TTFB |
|---|---|---|---|---|
| Phone 390, CPU ×4, 1.6 Mbps / 150 ms, first visit (with intro) | 2424 ms | **7088 ms** | 0.036 | 182 ms |
| Phone 390, same throttling, repeat visit (no intro) | 1808 ms | **8232 ms** | 0.016 | 339 ms |
| Desktop 1440, no throttling, first visit | 2316 ms | 2316 ms | 0.026 | 1837 ms |

Transfer on the phone run (unthrottled pass): HTML 46 KB · JS 181 KB · CSS 20 KB · fonts 105 KB · **images ~9.7 MB** · 76 requests.
INP was not measured (needs real interaction traces; Untested).

### 5. Changes made during this gate

- Local launch config: added a `web-prod` configuration (`next start -p 3200`) so the production build can be measured. Tooling only.
- `docs/quality/*.png`: 8 responsive screenshots.
- `frontend/.next`: rebuilt as a production build. `npm run dev` rebuilds its own files; nothing to undo.
- Started Docker Desktop and the existing Postgres/Redis containers; restarted the API (local dev only).
- Test traffic: a few rejected orders (unknown product, nothing saved) and photo searches (nothing saved). The in-memory rate-limit counter for the documentation IP `203.0.113.7` clears within an hour or on API restart.
- **No application code, schema or dependency was changed.**

### 6. Not applicable

| Item | Reason |
|---|---|
| Laravel/Inertia items (`$fillable`, Form Requests, `route:list`, `APP_DEBUG`, `composer audit`) | The stack is FastAPI + Next.js. The equivalents were checked: Pydantic input models, router dependency walk, `DOLABA_ENV`, npm audit. |
| Row-level security (Supabase/Postgres RLS) | No direct client database access; all access goes through the API with role checks. |
| IDOR between customer accounts | Shoppers have no accounts; orders are protected by random tokens (verified). |
| Email verification / registration throttling | There is no public sign-up. |
| Service-role keys in the client | No such keys exist. |
| Git-history secret scan | The folder is not a Git repository. |
| Bootstrap Sass partials / GSAP plugin registration | The project uses Tailwind and Lenis, not Bootstrap or GSAP. |

### 7. Remaining work and plan

**Phase A: code fixes I can do now (no infrastructure, no new dependencies):**
1. **PERF-01/02:**
   - Request store images at display size (Shopify CDN `width=` parameter; others through a resize proxy or the Next image optimizer).
   - Lazy-load cards below the fold.
   - Add a 900 px mobile version of the hero with `srcset`.
   - Re-measure under the same throttling.
2. **SEC-03/04:**
   - Take the client IP only from a trusted proxy hop (ignore a client-supplied `X-Forwarded-For` at the Next layer).
   - Add per-IP limits on photo search, outfits, fit advice and outbound clicks.
3. **SEC-05/08:**
   - Security headers in `next.config.ts` and the API (CSP in report-only mode first, `frame-ancestors 'none'` for admin, nosniff, Referrer-Policy).
   - Drop `X-Powered-By`.
   - Disable `/docs` outside development.
4. **SEC-06:** add a session version on users so logout and password changes revoke old tokens (one small migration).
5. **SEC-07:** block loopback, private, link-local and metadata IPs in `PoliteClient` after DNS resolution.
6. **SEC-09:** use `secrets.compare_digest`.
7. **A11Y-01..04:** darken the two greys, label the filter select, raise touch targets to 44 px, match accessible names.
8. **UX-01:** add `robots.txt` and `sitemap.xml`.
9. **PERF-05:** delete the unused hero files.

**Phase B: needs the owner or the server (at deploy):**
- **SEC-01:** create a least-privilege DB role for the app (no superuser, no CREATEROLE/CREATEDB); run migrations with a separate owner role.
- **SEC-02:** bind Postgres/Redis to `127.0.0.1` (or a private network), set strong passwords, require a Redis password.
- **SEC-11:**
  - set `DOLABA_ENV=production`, a long random `DOLABA_SECRET_KEY` and `DOLABA_COOKIE_SECURE=true`;
  - HTTPS with HSTS at the proxy;
  - change the admin password (SEC-10).
- Move rate limits to Redis when the API runs as more than one process.
- Run the API under a process manager with restart and a readiness check (PERF-04).
- Backups: nightly `pg_dump` plus `backend/media`, and **one tested restore** (no backup exists yet; Untested).
- Install and run `pip-audit` and `gitleaks` once the project is in Git.
- Build the frontend with the API running (UX-03).

**Untested:**
- INP;
- a real phone over the LAN address;
- screen readers;
- `prefers-reduced-motion` behaviour;
- axe on admin pages behind login;
- the Paymob live/sandbox round trip (covered by unit tests with signed payloads only);
- backup and restore.

**Release status:** **not launch-ready** until PERF-01, PERF-02 and SEC-01 are closed and the Medium items are fixed or explicitly accepted by the owner.

### 8. Deploy checklist (for Gate 3 sign-off)

- [ ] Phase A fixes merged; `pytest`, `tsc`, `eslint`, `next build` green.
- [ ] Re-measure LCP on mobile (target < 2.5 s) and record before/after here.
- [ ] Re-run axe on public and admin pages: 0 serious or critical.
- [ ] Production `.env`: `DOLABA_ENV=production`, new `DOLABA_SECRET_KEY`, `DOLABA_COOKIE_SECURE=true`, real `DOLABA_SITE_URL` / `DOLABA_API_PUBLIC_URL`, SMTP, `DOLABA_CORS_ORIGINS` set to the real domain only.
- [ ] Least-privilege DB user; DB and Redis not reachable from the internet.
- [ ] HTTPS + HSTS on the reverse proxy; the proxy overwrites `X-Forwarded-For` with the real client IP.
- [ ] `/docs` disabled; security headers present (verify with `curl -I`).
- [ ] Admin password changed; README kept out of the server and any public repo.
- [ ] Paymob: keys and HMAC secret set in Admin → Payments; webhook URL registered; one sandbox payment end to end.
- [ ] Backups scheduled; one restore tested.
- [ ] Rollback plan: keep the previous build and a DB dump taken right before the migration (`alembic downgrade -1` is ready for the last migration).
