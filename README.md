English | [العربية](README.ar.md)

# Wardrobe

## What's new in this release

- **Buy through Wardrobe:** a "Buy from Wardrobe" button + a checkout page + card payment via **Paymob** or **cash on delivery**. The order is sent to the brand automatically (email / signed webhook), or through a ready-made WhatsApp button.
- **Orders in the admin:** Orders (list + details + status change + re-send to the brand), **New order** to record a manual order, a **Payments** page for payment settings, and an **Orders** card on every brand's page.
- **Home page photos are now real (2026-11-30):**
  - **Why they changed:** the old photos turned out to be AI-generated. The original Pinterest photos were themselves AI (one of them had "/prompt" written on it), and they had no commercial license either. They were removed from `frontend/public/hero/`.
  - **"About Wardrobe" section:** real photos from **Unsplash**. Their license is free for commercial use without permission, and the photographers' names are listed at the bottom of the site.
  - **The hero:** went back to the previous image at the project owner's request (2026-12-01). Smaller versions were made for phones (480 and 640px, 7 and 11KB). ⚠️ This image is AI-generated and has no commercial license, so it should preferably be replaced before launch.
  - **Where the photos live:** all in `frontend/src/lib/editorialPhotos.ts`. To change a photo, just change the id.
  - **"Featured products" banner:** now shows **the brands' own photos**, from 4 different brands, and changes by itself with the catalog.
  - ⚠️ **Before launch:** get the brands' approval to use their photos in the banner.
  - **Next step:** a dedicated Wardrobe photo shoot with Egyptian models.
- **Monetization tools (2026-11-30):**
  - **"Sponsored":** a label shown on a paying brand's products in selected spots only (Featured and Pinned); the brand stays paid until a set date.
  - **Discount code:** per brand, shown on the product page with a copy button.
  - **`utm_source=wardrobe`:** added automatically to every link that goes to the store.
  - **Monthly report per brand:** in Admin → Brand reports, exportable as CSV or PDF.
  - **New pages:** Terms, Privacy, and "For brands" with a sign-up form.
  - **Database:** a new migration `e6b1f2a9c4d7` adds 4 columns to `brands` (`sponsored_until`, `discount_code`, `discount_note`, `discount_note_ar`).
- **Publishing products and completing their data (2026-11-30):**
  - **Published:** 456 products that were in review.
  - **Completed:** the category for 141 products, from the stored store data (product type, name and tags) after adding words to the dictionary.
  - **New categories:** Shorts, Skirts and Sets.
  - **Brands:** Tgs, Vega and Mzaco were activated, and `https://beyondegy.net/` was renamed to **Beyond**.
  - **Still in review:** 17 products, 16 without a clear category and one without a photo.
  - **Gender (men/women):** only filled in when it's written in the store's data.
  - **The command:** `python -m app.catalog_cli` (`add-categories` / `reclassify` / `publish` / `brand-status`); all of them have `--dry-run` and write to the audit log.
- **More accurate search by photo:** the right product is now in the top 10 results in 99% of tests instead of 54%. The garment type is now a suggestion instead of a filter. There's an accuracy test (`python -m app.vision.evaluate`), and search stays fast as the catalog grows.
- **Deleting a brand:** shows you how many products it has and how many of them are currently visible on the site; if some are visible, you must type the brand's name to confirm. Deleting hides the brand and all its products, and stops its collection sources.
- **Display name:** **Wardrobe / دولاب** (on the site, the admin and the emails). Technical names stayed as they are so nothing breaks: the settings `DOLABA_*`, the database `dolaba`, the headers `X-Dolaba-*`, and the order numbers `DLB-` and `DLG-`.
- **Product order everywhere:** the **Product order** page now covers Featured products, New arrivals, every category and every brand.
- **Brand logo:** a button that looks for the logo on the brand's website and gives you options, or you upload the logo yourself. The logo is saved in `backend/media/brand-logos/`.
- **On sale section:** gathers all discounted products on the home page, ordered from Product order (`GET /api/v1/home` returns `on_sale` and `on_sale_total`).
- **Site background:** light beige (`#f7f3ee`) instead of white.
- **Top-of-page image:** an open wardrobe; the grey version is shown and the colored version appears under the mouse or finger. There's a mirrored version for Arabic. Made with `python -m app.seed.hero_images`.
- **New home page:** your image (`frontend/public/hero/wardrobe-hero.webp`: a man in a coat, pieces on the podium, a girl in a blazer, with no text) at full screen width. Below it a glass panel with **search by photo** as the biggest and clearest button (orange and pulsing), plus an orange search-by-photo button in the header on every page.
- **Fit ID:** sizes are saved on the customer's device, size charts per brand and category from the admin (+ CSV), and size advice on the product page (`POST /api/v1/fit/recommend`).
- **One Order:** one cart for several brands and one payment (`POST /api/v1/orders/cart`), split into one order per brand (DLB-…) under one group (DLG-…). Shipping is per brand.
- **Build My Outfit:** a complete look from different brands based on budget, occasion and style, using AI + rules (`POST /api/v1/outfits`).
- **Prices & stock:**
  - Refresh from all stores with a button, and automatically every night at 3 AM Cairo time (`DOLABA_SCHEDULER=true`).
  - Manual edit per size: price, price before discount, and in stock or sold out. A manual edit gets locked 🔒 and the store refresh doesn't change it.
  - A "What changed" log.
  - Sold-out sizes appear struck through on the site.
- **Home page (home page layout):** an admin page where you choose the order of the sections and hide the ones you don't want, the Featured products and their order, the featured brands, and the order of the Categories. The setting is stored in `app_settings` (key `home_layout`), and the site reads it from `GET /api/v1/home`.
- **Product order:** an admin page where you choose, for each category (and also for "All products"), which products appear first and in what order; the rest come after them from newest to oldest. The default sort on the site is now **"Recommended"** (`sort=featured`). The setting is stored in `app_settings` (key `product_order`).
- **Featured products:** a new section on the home page, with a large image above it and the products you picked below it, in order. If you haven't picked any, it shows discounted products.
- **"About Wardrobe" section:** a warm background and two photos instead of the empty space, and the "How we work" heading was removed (the menu link is now "About Wardrobe").
- **Admin:** a new look (dark sidebar with icons, cards, bigger buttons and fields, a drawer on mobile).

---

Fashion discovery and product comparison platform — Egypt first, Arabic & English.

Wardrobe aggregates products from many fashion brands into one searchable catalog and
redirects shoppers to the original retailer. It does not hold inventory.

**How to use the site and the admin dashboard (Arabic): [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).**

See [`docs/LAMMA-spec-v1.md`](docs/LAMMA-spec-v1.md) for the approved product & engineering
specification, and [`docs/architecture.md`](docs/architecture.md) for how this repository
implements it.

## Security and speed before deployment (from QUALITY_REPORT.md)

- **Quality report:** `QUALITY_REPORT.md` at the root of the project. It has everything that was checked, the results, and what still needs to be done at deployment time.
- **Protections added:**
  - **Headers:** the site and the API send security headers (CSP, X-Frame-Options, nosniff and Referrer-Policy). The API's `/docs` page is closed except in development mode.
  - **Rate limits:**
    - Search by photo: 20 searches per minute per customer, and no more than two searches at the same moment for the whole server.
    - Style me a look: 20 per minute.
    - Size advice: 60 per minute.
    - Logging clicks on "Go to store": 60 per minute.
  - **Logout now ends the session on all devices.** Changing the password or the role, or deactivating the account, also ends old sessions. This is done with the `users.session_version` column.
  - **The server won't open any internal address:** such as 127.0.0.1, 10.x, 192.168.x or 169.254.169.254, not even if it gets a redirect to one. This covers fetching stores, logos and the brands' webhooks. If you need to try a store on your local network, set `DOLABA_ALLOW_PRIVATE_FETCH=true` temporarily.
- **Images:**
  - Product images on Shopify are requested at the right size (`width=`) instead of the original size.
  - Home page images have smaller versions (900, 1200 and 1672) in `frontend/public/hero/`.
  - The second image that appears when the mouse hovers over a product isn't loaded on mobile.
- **Deploying to the server:** all the steps are in the next section, "Deploying to a server". The ready-made deploy files are in the `deploy/` folder.

## Deploying to a server (VPS)

This site is Python (FastAPI) + Node (Next.js) + PostgreSQL, so it won't work on regular cPanel/shared hosting.
It needs a **VPS** (for example Hostinger VPS, DigitalOcean or Contabo) running **Ubuntu 24.04**, with at least **4GB RAM**, because search by photo uses about 1.5–2GB.

### Ready-made files in `deploy/`

| File | What it does |
|---|---|
| `deploy/env.production.example` | Template for the server's `.env` file. The API **refuses to start** if any value is unsafe, and tells you what's wrong. |
| `deploy/postgres/create_roles.sql` | Creates the database and two users: `wardrobe_owner` (for migrations only) and `wardrobe_app` (the one the site uses: it reads and writes rows, but can't alter or drop tables). |
| `deploy/nginx/wardrobe.conf` | nginx settings: HTTPS, HSTS, the visitor's real address (`X-Forwarded-For`), a rate limit on sign-in, and images from disk with a long cache. |
| `deploy/systemd/wardrobe-api.service` | Runs the API, restarts it by itself if it crashes, and only considers it "running" once `/ready` returns 200. |
| `deploy/systemd/wardrobe-web.service` | Runs the site (Next.js). |
| `deploy/systemd/wardrobe-backup.*` | A backup every night at 5 AM Cairo time. |
| `deploy/backup/backup.sh` and `restore.sh` | Backup and restore. They were tested here on a real copy, and the numbers matched. |
| `deploy/update.sh` | Any later update: takes a backup, runs migrations, builds, and restarts. |

### First-time steps (in order)

1. **Prepare the server:**
   ```bash
   sudo apt update && sudo apt install -y nginx postgresql-16 postgresql-16-pgvector python3-venv python3-dev build-essential curl certbot python3-certbot-nginx
   curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs
   sudo adduser --system --group --home /srv/wardrobe wardrobe
   ```
   ⚠️ Python 3.11 or newer is required (Ubuntu 24.04 has 3.12). Pillow's security fixes need it.
2. **Upload the code** to `/srv/wardrobe` (git or zip). **Don't upload** your machine's `.env`, `node_modules` or `.venv`.
3. **Database:** create two long passwords (`openssl rand -hex 24`) and run:
   ```bash
   sudo -u postgres psql -v ON_ERROR_STOP=1 -v owner_password="'PASS1'" -v app_password="'PASS2'" -v db_name=wardrobe -f /srv/wardrobe/deploy/postgres/create_roles.sql
   ```
   Postgres on Ubuntu listens on `127.0.0.1` only by default; leave it that way.
4. **Settings file:** `cp deploy/env.production.example .env`, and fill in the values: the two passwords, a new `DOLABA_SECRET_KEY`, and the domain. Then `chmod 600 .env`.
5. **First run:** `sudo -u wardrobe bash deploy/update.sh`. This installs the dependencies, creates the tables, and builds the site.
   First time only: `backend/.venv/bin/pip install -e "backend[vision]"`, then `python -m app.seed.seed`, then, if you want demo data: `python -m app.seed.demo`.
6. **systemd:** copy the `deploy/systemd/*` files to `/etc/systemd/system/`, then:
   ```bash
   sudo systemctl daemon-reload && sudo systemctl enable --now wardrobe-api wardrobe-web wardrobe-backup.timer
   ```
   So that `update.sh` can restart the services, add this line with `sudo visudo -f /etc/sudoers.d/wardrobe`:
   `wardrobe ALL=NOPASSWD: /usr/bin/systemctl restart wardrobe-api, /usr/bin/systemctl restart wardrobe-web`
7. **nginx and HTTPS:** copy `deploy/nginx/wardrobe.conf` to `/etc/nginx/sites-available/wardrobe`, change `wardrobe.example` to your domain, and create a link in `sites-enabled`. Then:
   `sudo certbot --nginx -d yourdomain -d www.yourdomain` then `sudo nginx -t && sudo systemctl reload nginx`.
8. **First admin:** `cd backend && .venv/bin/python -m app.admin_cli create-user the-email --role admin --name "Al-Mutasim Bellah"`. The password is shown **once**, so save it in a password manager.
9. **Backup:** create `/etc/wardrobe/backup.env` (`chmod 600`, owned by `wardrobe`) containing:
   `BACKUP_DB_URL=postgresql://wardrobe_owner:PASS1@127.0.0.1:5432/wardrobe`.
   Then try it once: `sudo systemctl start wardrobe-backup && journalctl -u wardrobe-backup -n 20`.
   A copy off the server is also recommended: set up `rclone` and set `RCLONE_REMOTE`.
10. **Firewall:** `sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable`.

### After deployment

- **Updating:** upload the new code, then `sudo -u wardrobe bash deploy/update.sh`.
- **Site status:** `curl http://127.0.0.1:8000/ready` from the server; it must return `"status":"ok"`. If it says `migrations: behind`, `alembic upgrade head` wasn't run.
- **Logs:** `journalctl -u wardrobe-api -f` and `journalctl -u wardrobe-web -f`.
- **Restore:** `deploy/backup/restore.sh <.dump file> <empty database URL> [images file]`. The script refuses to write over a database that has tables.

### Share image (link previews on WhatsApp, Facebook, LinkedIn)

- **Image:** `frontend/public/og/wardrobe-share.jpg`, a **1200×630** JPEG under **300 KB** (WhatsApp skips bigger ones). The name and key visual sit in the centre, because WhatsApp sometimes shows a small square crop.
- **Tags** (`og:*`, `twitter:*`) are rendered on the server by `frontend/src/lib/seo.ts`; every public page calls `shareMeta(...)`. Product pages use the product's own first photo, and every other page uses the branded card.
- **Absolute https URLs** come from `DOLABA_SITE_URL` in `.env`. It must be set at build time (`deploy/update.sh` loads it).
- **Icons:** `frontend/src/app/favicon.ico`, `icon.svg`, `icon1.png` (32×32) and `apple-icon.png` (180×180). Next.js adds the tags itself.

**To replace the image:** save a new 1200×630 JPEG over `wardrobe-share.jpg` and rebuild. The URL carries `?v=<file mtime>`, so WhatsApp fetches the new one.
**Check after deploy:** `curl -A "WhatsApp/2.23.20.0 A" https://your-domain/ar | grep og:`, and the `og:image` URL must answer `200 image/jpeg`.

### Protections in the deploy files

- **Database user:** the site runs as `wardrobe_app`. If someone finds an SQL flaw, they can't drop tables or create users. And if `.env` has a superuser, the API refuses to start in production.
- **In production the API refuses to start** if `DOLABA_SECRET_KEY` is short or the default, if `DOLABA_COOKIE_SECURE` isn't true, if any address isn't https, or if CORS includes localhost.
- **nginx writes the visitor's address itself** (`X-Forwarded-For $remote_addr`), and uvicorn only trusts that header from 127.0.0.1. So nobody can fake their address to get around the rate limits.
- **In docker-compose** (on your machine), Postgres and Redis are bound to `127.0.0.1` only, so nobody on the Wi-Fi can reach them.
- **The nightly price refresh** runs only once even if there's more than one process, using a PostgreSQL advisory lock.

## Repository layout

```text
backend/            Python 3.10+ (server: 3.11+) / FastAPI modular monolith + collection workers
  app/api/v1/       Public API (brands, products, categories, search, compare, clicks)
  app/models/       SQLAlchemy models (source of truth for the PostgreSQL schema)
  app/collectors/   Source adapters implementing the BaseCollector contract
  app/normalization Dictionaries & normalizers (colors, materials, categories, prices)
  app/seed/         Category taxonomy, colors and materials seed data
  alembic/          Database migrations
frontend/           Next.js + TypeScript + Tailwind, /ar (RTL) and /en (LTR)
docs/               Specification, architecture notes, conventions
deploy/             Server files: nginx, systemd, DB roles, backup/restore, update script
docker-compose.yml  Local PostgreSQL, Redis and Meilisearch (bound to 127.0.0.1)
```

## Quick start — VS Code on Windows (already set up)

Open Docker Desktop first, then in VS Code open three terminals (Terminal → New Terminal,
or `Ctrl+Shift+5` to split). The commands call the venv's Python directly, so no
activation script or execution-policy change is needed.

**Terminal 1 — database (once per boot):**

```powershell
cd E:\WorkShop\Programming\LAMMA
docker compose up -d postgres redis
```

**Terminal 2 — API (keep open):**

```powershell
cd E:\WorkShop\Programming\LAMMA\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --reload
```

Wait for `Application startup complete` (~15 s while the photo-search model loads).

**Terminal 3 — website (keep open):**

```powershell
cd E:\WorkShop\Programming\LAMMA\frontend
npm run dev
```

Then open http://localhost:3100 (site), http://localhost:3100/admin (dashboard),
http://127.0.0.1:8000/docs (API docs). Stop a server with `Ctrl+C`.

**Forgot the admin password?** Run from the `backend` folder (that's where `.venv` lives):

```powershell
cd E:\WorkShop\Programming\LAMMA\backend
.\.venv\Scripts\python.exe -m app.admin_cli reset-password you@example.com
```

## Local development

Prerequisites: Docker Desktop, Python 3.10+, Node 20+.

```bash
cp .env.example .env
docker compose up -d postgres redis
```

Backend:

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows; use `source .venv/bin/activate` elsewhere
pip install -e ".[dev]"
alembic upgrade head
python -m app.seed.seed        # categories, colors, materials (idempotent)
python -m app.seed.demo        # optional: fictional demo catalog for local dev
uvicorn app.main:app --reload
```

API docs are then at http://localhost:8000/docs.

Frontend:

```bash
cd frontend
npm install
npm run dev
```

The site is at http://localhost:3100 (redirects to `/ar`). Port 3100 is used so Wardrobe never collides with other local apps on 3000.

### Admin dashboard

http://localhost:3100/admin — manage brands, products (details, prices, images, material),
categories, data-quality issues, collection jobs, users, and the photo-search index. Every
change is recorded in the audit log.

Create the first account (the password is generated and printed once):

```bash
cd backend
python -m app.admin_cli create-user you@example.com --role admin
python -m app.admin_cli reset-password you@example.com   # if you lose it
```

Roles: **admin** (everything, incl. users and audit log), **editor** (edit the catalog),
**viewer** (read-only). Outside development, set `DOLABA_SECRET_KEY` to a long random value
and `DOLABA_COOKIE_SECURE=true` (HTTPS) — the API refuses to start without a real secret.

**Requests:** the public site's Contact / "List your brand" form posts to `POST /api/v1/contact`
(5 per IP per hour, honeypot field) and lands under Admin → **Requests**.

**Public site design:** Lumora-style system in `frontend/src/app/site.css` (scoped to
`html.site`, so the admin is unaffected), components in `frontend/src/components/site/`, copy
in `frontend/src/lib/siteCopy.ts`. Smooth scrolling uses Lenis. The hero pictures are
temporary renders (`python -m app.seed.hero_images`); replace `frontend/public/hero/base.jpg`
and `reveal.jpg` with two real photos of the same framing.

**Adding products**

- *From a brand's website:* Brands → open the brand → **Sources & product import** → paste
  the store URL → **Detect** (checks robots.txt and the platform: Shopify via
  `/products.json`, other shops via sitemap + schema.org data) → choose the collection
  permission and tick the confirmation that the site's terms allow it → **Import products**.
  Imported products wait in *review* unless "Publish immediately" is ticked; publish them all
  from Products (filter by brand + status *review*) → **Publish all**. Re-importing updates
  prices/availability without duplicates and keeps your manual edits. Progress and results
  are under **Collection jobs**.
- *By hand:* Products → **+ New product** (brand, name, category, store link, variants with
  prices), then upload images on the product page.

The dashboard reaches the API through the Next.js proxy (`/api/*`, `/media/*` →
`DOLABA_API_PROXY`, default `http://127.0.0.1:8000`) so its session cookie stays first-party.

> **Dev tip:** to test from a phone on the same Wi-Fi, open `http://<this PC's LAN IP>:3100`.
> `next.config.ts` trusts this machine's own LAN addresses automatically; for any other host
> name add it with `DOLABA_DEV_ORIGINS=host1,host2`. Windows Firewall must allow Node on
> private networks.

### Search by photo (visual search)

Products are matched by image similarity using the open-source
[Marqo FashionSigLIP](https://huggingface.co/Marqo/marqo-fashionSigLIP) model, stored in
PostgreSQL with pgvector. Optional extra install (~1 GB with CPU-only torch):

```bash
cd backend
pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m app.seed.demo_images   # optional: silhouettes for the demo catalog
python -m app.vision.indexer     # embeds every product image that has no vector yet
```

- The first model load downloads the weights once (~800 MB) to the Hugging Face cache.
- The model needs ~1.5 GB RAM per process. Don't run the indexer while the API is
  running on a machine with little free memory — each process loads its own copy.
- Only photos of **live** products (active product + active brand) are indexed.
- Brand photos (`brand_feed` / `brand_granted`, set via `DOLABA_EMBEDDABLE_IMAGE_PERMISSIONS`)
  are always included; store photos (`link_only`) are included while the admin switch
  **Include store photos** is on (default).
- Downloaded files are kept in `backend/media/indexed/` (named by hash) so a rebuild reuses
  them; the site still shows each photo from its original address. Budget roughly 1 MB per
  photo.
- **Admin → Photo search**: coverage numbers, *Index waiting photos*, *Rebuild everything*,
  live progress with *Stop*, and the switches *Index automatically when a product goes live*
  and *Include store photos* (admins only). With auto-index on, publishing a product,
  bulk-publishing, activating a brand or importing with "Publish immediately" indexes the
  photos right away (when the API has the model loaded).
- Without the `vision` extra the API runs normally and `/api/v1/search/image` returns 503.

#### Search-by-photo accuracy and speed (2026-11-30)

- **The code:** all of the search is in `app/services/visual_search.py`. The API and the accuracy test both use it, so they measure exactly the same thing.
- **Accuracy test:** `python -m app.vision.evaluate`, and it's read-only. It has 3 kinds of queries:
  - Another photo of the same product.
  - A photo edited to look like a phone photo: cropped, tilted and on a busy background.
  - Your real photos from `data/eval/visual/cases.csv`.
- **First result (226 queries, 17 visible products):**

  | | R@1 | R@10 |
  |---|---|---|
  | Before: automatic category filter | 52% | 54% |
  | After: ranking by similarity only, category as a suggestion | **94%** | **99%** |

  The model itself was excellent from the start. What was ruining the result was that the category guess was a **mandatory filter**: if the guess was wrong (it's right only 57% of the time), or the product had no category, the right product disappeared completely.
  Now the guess is a suggestion ("Looks like: … · show only these"). There's a `CATEGORY_BONUS` if you want to give the category a light weight later; its value is 0 because any value lowered accuracy in the test.
- **Speed as the catalog grows:**
  - Up to 20 thousand images: a full comparison (exact scan), which is accurate and fast at that size.
  - Beyond that, and without a category or brand filter: the site takes the nearest 400 images from the HNSW index.
  - **Tested on 117 thousand images:** 47ms instead of 892ms (19 times faster), with the same results in 98.6% of cases.
  - If the index doesn't find enough results, the site falls back to the full comparison by itself.
- **Note:** 3 of the 17 visible products have no category. Give them one from the admin.

> **Upgrading an existing local database:** the Postgres image changed from
> `postgres:16-alpine` to `pgvector/pgvector:pg16`. Alpine (musl) and Debian (glibc) sort
> text differently, so indexes built under the old image are silently corrupt under the
> new one (unique constraints stop working). After switching, run once:
> `docker compose exec postgres psql -U dolaba -d dolaba -c "REINDEX DATABASE dolaba;"`

> **Windows tip:** use `127.0.0.1` rather than `localhost` for the API URL. On Windows,
> `localhost` tries IPv6 first and each request waits ~2 s before falling back.

### Stores built with JavaScript (the "rendered" reader)

Some shops (Nuxt/Next/React storefronts such as locallyeg.com) send an empty page and load the
product with JavaScript. **Detect** recognises this and picks the `rendered` adapter: product
URLs come from the sitemap (including sitemaps named in robots.txt and sitemap indexes), and
each page is opened in headless Chromium and read once it has finished loading. robots.txt is
checked per page, pages are at least 3 s apart, the browser uses Wardrobe's own User-Agent, and
images/fonts/media are never downloaded (images get a 1×1 placeholder). One-time install:

```bash
cd backend
pip install -e ".[render]"
python -m playwright install chromium
```

Multi-brand stores: when a page links to a brand, the product is filed under that brand (a new
one starts as `pending`, hidden until staff activate it). An import that finds 0 products is
recorded as `failed` with an explanation.

Tests:

```bash
cd backend && pytest
```

Tests run on their **own database** (`lamma_test`, created and migrated automatically by
`tests/conftest.py`) and refuse to run on any database whose name doesn't end in `_test`, so
they never touch the site's data.
