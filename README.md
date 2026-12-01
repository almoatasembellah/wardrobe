# Wardrobe

## بيانات الدخول (Credentials)

> الباسوردات الحقيقية في `CREDENTIALS.local.md` على جهازك بس، والملف ده مش بيترفع على GitHub (موجود في `.gitignore`).

| الحاجة | القيمة |
|---|---|
| الموقع (محلي) | http://localhost:3100 — من الموبايل: `http://<IP جهازك>:3100` |
| لوحة التحكم | http://localhost:3100/admin |
| دخول الأدمن | في `CREDENTIALS.local.md`. أول أدمن بيتعمل بـ `python -m app.admin_cli create-user <email> --role admin` |
| الـ API (محلي) | http://127.0.0.1:8000 — التوثيق: http://127.0.0.1:8000/docs |
| الداتابيز (محلي) | PostgreSQL 16 على `127.0.0.1:5432` — DB: `dolaba` — user: `dolaba` (الباسورد الافتراضي للتطوير في `docker-compose.yml`) |
| داتابيز الـ tests | `dolaba_test` (بتتعمل لوحدها) |
| Paymob / SMTP | من Admin ← Payments و`DOLABA_SMTP_*` في `.env`. مش محفوظين هنا |
| السيرفر | _(لسه مفيش)_ — الداتابيز هتبقى `wardrobe` بالمستخدمين `wardrobe_app` و`wardrobe_owner`، والباسوردات في `.env` على السيرفر بس |

## الجديد في الإصدار ده

- **الشراء من دولاب:** زرار "اشتري من دولاب" + صفحة checkout + دفع بالكارت عن طريق **Paymob** أو **الدفع عند الاستلام**. الأوردر بيتبعت للبراند أوتوماتيك (إيميل / webhook موقّع)، أو بزرار WhatsApp جاهز.
- **الأوردرات في الأدمن:** Orders (قائمة + تفاصيل + تغيير الحالة + إعادة الإرسال للبراند) و**New order** لتسجيل أوردر يدوي، وصفحة **Payments** لإعدادات الدفع، وكارت **Orders** في صفحة كل براند.
- **صور الصفحة الأولى بقت حقيقية (2026-11-30):**
  - **ليه اتغيرت:** الصور القديمة طلعت معمولة بالذكاء الاصطناعي. صور Pinterest الأصلية نفسها كانت AI (على واحدة منهم مكتوب "/prompt")، وكمان مالهاش ترخيص تجاري. اتشالت من `frontend/public/hero/`.
  - **قسم "عن دولاب":** صور حقيقية من **Unsplash**. ترخيصها مجاني للاستخدام التجاري ومن غير إذن، وأسماء المصورين مكتوبة في آخر الموقع.
  - **الـ hero:** رجع للصورة السابقة بطلب صاحب المشروع (2026-12-01). اتعملها نسخ أصغر للموبايل (480 و640px، 7 و11KB). ⚠️ الصورة دي معمولة بالـ AI ومن غير ترخيص تجاري، فيُفضّل تتبدّل قبل الإطلاق.
  - **مكان الصور:** كلها في `frontend/src/lib/editorialPhotos.ts`. عشان تغيّر صورة، غيّر الـ id بس.
  - **بانر "منتجات مختارة":** بقى بيعرض **صور البراندات نفسها**، من 4 براندات مختلفة، وبيتغير لوحده مع الكتالوج.
  - ⚠️ **قبل الإطلاق:** خد موافقة البراندات على استخدام صورهم في البانر.
  - **الخطوة الجاية:** تصوير خاص بدولاب بموديلز مصريين.
- **أدوات الكسب من الموقع (2026-11-30):**
  - **«مُموّل»:** كلمة بتظهر على منتجات البراند المدفوع في الأماكن المختارة بس (Featured وPinned)، والبراند بيبقى مدفوع لحد تاريخ معيّن.
  - **كود خصم:** لكل براند، بيظهر في صفحة المنتج ومعاه زرار نسخ.
  - **`utm_source=wardrobe`:** بيتضاف أوتوماتيك على كل لينك بيروح للمتجر.
  - **تقرير شهري لكل براند:** في Admin ← Brand reports، ويتصدّر CSV أو PDF.
  - **صفحات جديدة:** الشروط، والخصوصية، و«للبراندات» وفيها فورم تسجيل.
  - **الداتابيز:** migration جديد `e6b1f2a9c4d7` بيضيف 4 أعمدة في `brands` (`sponsored_until`، و`discount_code`، و`discount_note`، و`discount_note_ar`).
- **نشر المنتجات وتكملة بياناتها (2026-11-30):**
  - **اتنشر:** 456 منتج كانوا في review.
  - **اتكمّل:** القسم لـ 141 منتج، من بيانات المتجر المتخزنة (نوع المنتج والاسم والـ tags) بعد ما زودت كلمات في القاموس.
  - **أقسام جديدة:** Shorts وSkirts وSets.
  - **البراندات:** Tgs وVega وMzaco اتفعّلوا، و`https://beyondegy.net/` اتغيّر اسمه لـ **Beyond**.
  - **فضلوا في review:** 17 منتج، 16 مالهمش قسم واضح وواحد من غير صورة.
  - **النوع (رجالي/حريمي):** ماتملاش غير لو مكتوب في بيانات المتجر.
  - **الأمر:** `python -m app.catalog_cli` (`add-categories` / `reclassify` / `publish` / `brand-status`)، وكلهم فيهم `--dry-run`، وبيكتبوا في الـ audit log.
- **البحث بالصورة أدق:** المنتج الصح بقى في أول 10 نتايج في 99% من الاختبارات بدل 54%. نوع القطعة بقى اقتراح بدل فلتر. وفيه اختبار دقة (`python -m app.vision.evaluate`)، والبحث بيفضل سريع لما الكتالوج يكبر.
- **مسح البراند:** بيوريك عدد منتجاته وكام منهم ظاهر في الموقع دلوقتي، ولو فيه منتجات ظاهرة لازم تكتب اسم البراند عشان تأكد. المسح بيخفي البراند ومنتجاته كلها، وبيوقف مصادر السحب بتاعته.
- **الاسم الظاهر:** **Wardrobe / دولاب** (في الموقع والأدمن والإيميلات). الأسماء التقنية فضلت زي ما هي عشان مفيش حاجة تبوظ: الإعدادات `DOLABA_*`، والداتابيز `dolaba`، والـ headers `X-Dolaba-*`، وأرقام الأوردرات `DLB-` و`DLG-`.
- **ترتيب المنتجات في كل مكان:** صفحة **Product order** بقت فيها Featured products وNew arrivals وكل قسم وكل براند.
- **لوجو البراند:** زرار يدوّر على اللوجو في موقع البراند ويطلعلك اختيارات، أو ترفع اللوجو بنفسك. اللوجو بيتحفظ في `backend/media/brand-logos/`.
- **قسم العروض (On sale):** بيجمع كل المنتجات اللي عليها خصم في الصفحة الأولى، وترتيبه من Product order (`GET /api/v1/home` بيرجّع `on_sale` و`on_sale_total`).
- **خلفية الموقع:** بيج فاتح (`#f7f3ee`) بدل الأبيض.
- **صورة أول الصفحة:** دولاب مفتوح، النسخة الرمادي ظاهرة والنسخة الملونة بتظهر تحت الماوس أو الصباع. فيه نسخة معكوسة للعربي. اتعملت بـ `python -m app.seed.hero_images`.
- **صفحة أولى جديدة:** الصورة بتاعتك (`frontend/public/hero/wardrobe-hero.webp`: راجل بالبالطو، وقطع على البوديوم، وبنت بالبليزر، من غير كلام مكتوب) بعرض الشاشة. تحته لوحة زجاج فيها **البحث بالصورة** كأكبر زرار وأوضحه (برتقاني ونابض)، وكمان زرار برتقاني للبحث بالصورة في الهيدر في كل الصفحات.
- **Fit ID:** المقاسات بتتحفظ على جهاز العميل، وجداول مقاسات لكل براند وقسم من الأدمن (+ CSV)، ونصيحة المقاس في صفحة المنتج (`POST /api/v1/fit/recommend`).
- **One Order:** سلة واحدة لكذا براند ودفعة واحدة (`POST /api/v1/orders/cart`)، وبتتقسم أوردر لكل براند (DLB-…) تحت مجموعة واحدة (DLG-…). الشحن لكل براند.
- **Build My Outfit:** لوك كامل من براندات مختلفة على حسب الميزانية والمناسبة والستايل، بالذكاء الاصطناعي + قواعد (`POST /api/v1/outfits`).
- **Prices & stock (الأسعار والمقاسات):**
  - تحديث من كل المتاجر بزرار، وأوتوماتيك كل ليلة الساعة ٣ بتوقيت القاهرة (`DOLABA_SCHEDULER=true`).
  - تعديل يدوي لكل مقاس: السعر، والسعر قبل الخصم، ومتاح ولا خلصان. التعديل اليدوي بيتقفل 🔒 والتحديث من المتجر مش بيغيّره.
  - سجل "What changed".
  - المقاسات الخلصانة بتظهر مشطوبة في الموقع.
- **Home page (ترتيب الصفحة الأولى):** صفحة في الأدمن بتختار منها ترتيب الأقسام وتخفي اللي مش عايزه، والمنتجات المختارة (Featured products) وترتيبها، والبراندات المختارة، وترتيب الأقسام (Categories). الإعداد متخزن في `app_settings` (المفتاح `home_layout`)، والموقع بيقراه من `GET /api/v1/home`.
- **Product order (ترتيب المنتجات):** صفحة في الأدمن بتختار منها لكل قسم (وكمان لـ "كل المنتجات") المنتجات اللي تظهر الأول وبأي ترتيب، والباقي بييجي بعدها من الأحدث للأقدم. الترتيب الافتراضي في الموقع بقى **"المقترح"** (`sort=featured`). الإعداد متخزن في `app_settings` (المفتاح `product_order`).
- **Featured products:** قسم جديد في الصفحة الأولى، فوقه صورة كبيرة، وتحته المنتجات اللي اخترتها بالترتيب. لو مااخترتش حاجة، بيعرض منتجات عليها خصم.
- **قسم "عن دولاب":** خلفية دافية وصورتين بدل المساحة الفاضية، واتشال عنوان "إزاي بنشتغل" (اللينك في القائمة بقى "عن دولاب").
- **الأدمن:** شكل جديد (sidebar غامق بأيقونات، كروت، أزرار وخانات أكبر، drawer على الموبايل).

---

Fashion discovery and product comparison platform — Egypt first, Arabic & English.

Wardrobe aggregates products from many fashion brands into one searchable catalog and
redirects shoppers to the original retailer. It does not hold inventory.

**How to use the site and the admin dashboard (Arabic): [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).**

See [`docs/LAMMA-spec-v1.md`](docs/LAMMA-spec-v1.md) for the approved product & engineering
specification, and [`docs/architecture.md`](docs/architecture.md) for how this repository
implements it.

## الأمان والسرعة قبل النشر (من QUALITY_REPORT.md)

- **تقرير الجودة:** `QUALITY_REPORT.md` في أول المشروع. فيه كل اللي اتفحص، والنتايج، واللي لسه محتاج يتعمل وقت النشر.
- **الحماية اللي اتضافت:**
  - **الـ Headers:** الموقع والـ API بيبعتوا security headers (CSP وX-Frame-Options وnosniff وReferrer-Policy). وصفحة `/docs` بتاعة الـ API مقفولة غير في وضع development.
  - **حد عدد الطلبات:**
    - البحث بالصورة: 20 بحث في الدقيقة لكل عميل، ومش أكتر من بحثين في نفس اللحظة للسيرفر كله.
    - نسّقلي لوك: 20 في الدقيقة.
    - نصيحة المقاس: 60 في الدقيقة.
    - تسجيل الضغطات على "الذهاب للمتجر": 60 في الدقيقة.
  - **الـ Logout بقى بيقفل الجلسة على كل الأجهزة.** وكمان تغيير الباسورد أو الدور (role) أو إيقاف الحساب بيقفل الجلسات القديمة. ده عن طريق عمود `users.session_version`.
  - **السيرفر مش بيفتح أي عنوان داخلي:** زي 127.0.0.1 أو 10.x أو 192.168.x أو 169.254.169.254، ولا لو جاله redirect ليه. ده بيشمل جلب المتاجر واللوجوهات وwebhook البراندات. لو محتاج تجرب متجر على شبكتك المحلية، خلّي `DOLABA_ALLOW_PRIVATE_FETCH=true` مؤقتًا.
- **الصور:**
  - صور المنتجات اللي على Shopify بتتطلب بالمقاس المناسب (`width=`) بدل الحجم الأصلي.
  - صور الصفحة الأولى ليها نسخ أصغر (900 و1200 و1672) في `frontend/public/hero/`.
  - الصورة التانية اللي بتظهر لما الماوس يعدّي على المنتج مش بتتحمل على الموبايل.
- **النشر على السيرفر:** كل الخطوات في القسم اللي جاي "النشر على سيرفر". ملفات النشر الجاهزة في فولدر `deploy/`.

## النشر على سيرفر (VPS)

الموقع ده Python (FastAPI) + Node (Next.js) + PostgreSQL، فمش هينفع على cPanel/shared hosting العادي.
محتاج **VPS** (مثلًا Hostinger VPS أو DigitalOcean أو Contabo) عليه **Ubuntu 24.04**، وفيه على الأقل **4GB RAM**، لأن البحث بالصورة بيستهلك حوالي 1.5–2GB.

### الملفات الجاهزة في `deploy/`

| الملف | بيعمل إيه |
|---|---|
| `deploy/env.production.example` | قالب ملف `.env` بتاع السيرفر. الـ API **بيرفض يشتغل** لو فيه قيمة مش آمنة، وبيقولك إيه اللي غلط. |
| `deploy/postgres/create_roles.sql` | بيعمل الداتابيز ومستخدمين: `wardrobe_owner` (للـ migrations بس) و`wardrobe_app` (اللي الموقع بيستخدمه: يقرا ويكتب صفوف، لكن مايقدرش يغيّر أو يمسح جداول). |
| `deploy/nginx/wardrobe.conf` | إعدادات nginx: HTTPS، وHSTS، وعنوان الزائر الحقيقي (`X-Forwarded-For`)، وحد طلبات على تسجيل الدخول، والصور من الديسك مع cache طويل. |
| `deploy/systemd/wardrobe-api.service` | بيشغّل الـ API، وبيرجّعه لوحده لو وقع، ومابيعتبرهوش "شغال" غير لما `/ready` يرد 200. |
| `deploy/systemd/wardrobe-web.service` | بيشغّل الموقع (Next.js). |
| `deploy/systemd/wardrobe-backup.*` | backup كل ليلة الساعة 5 الفجر بتوقيت القاهرة. |
| `deploy/backup/backup.sh` و`restore.sh` | الـ backup والاسترجاع. اتجربوا هنا على نسخة حقيقية، والأرقام طلعت مطابقة. |
| `deploy/update.sh` | أي تحديث بعد كده: بيعمل backup، وmigrations، وbuild، ويعيد التشغيل. |

### الخطوات أول مرة (بالترتيب)

1. **جهّز السيرفر:**
   ```bash
   sudo apt update && sudo apt install -y nginx postgresql-16 postgresql-16-pgvector python3-venv python3-dev build-essential curl certbot python3-certbot-nginx
   curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs
   sudo adduser --system --group --home /srv/wardrobe wardrobe
   ```
   ⚠️ لازم Python 3.11 أو أحدث (Ubuntu 24.04 فيه 3.12). إصلاحات الأمان بتاعة Pillow محتاجاها.
2. **ارفع الكود** على `/srv/wardrobe` (git أو zip). **ماترفعش** `.env` بتاع جهازك، ولا `README.md` ده (فيه باسوردات)، ولا `node_modules` أو `.venv`.
3. **الداتابيز:** اعمل باسوردين طوال (`openssl rand -hex 24`) وشغّل:
   ```bash
   sudo -u postgres psql -v ON_ERROR_STOP=1 -v owner_password="'PASS1'" -v app_password="'PASS2'" -v db_name=wardrobe -f /srv/wardrobe/deploy/postgres/create_roles.sql
   ```
   Postgres على Ubuntu بيسمع على `127.0.0.1` بس من الأول، سيبه كده.
4. **ملف الإعدادات:** `cp deploy/env.production.example .env`، واملا القيم: الباسوردين، و`DOLABA_SECRET_KEY` جديد، والدومين. وبعدها `chmod 600 .env`.
5. **التشغيل الأول:** `sudo -u wardrobe bash deploy/update.sh`. ده بيسطّب الحاجات، ويعمل الجداول، ويبني الموقع.
   أول مرة بس: `backend/.venv/bin/pip install -e "backend[vision]"`، وبعدها `python -m app.seed.seed`، وبعدها لو عايز داتا demo: `python -m app.seed.demo`.
6. **systemd:** انسخ ملفات `deploy/systemd/*` لـ `/etc/systemd/system/`، وبعدها:
   ```bash
   sudo systemctl daemon-reload && sudo systemctl enable --now wardrobe-api wardrobe-web wardrobe-backup.timer
   ```
   وعشان `update.sh` يقدر يعيد التشغيل، ضيف السطر ده بـ `sudo visudo -f /etc/sudoers.d/wardrobe`:
   `wardrobe ALL=NOPASSWD: /usr/bin/systemctl restart wardrobe-api, /usr/bin/systemctl restart wardrobe-web`
7. **nginx وHTTPS:** انسخ `deploy/nginx/wardrobe.conf` لـ `/etc/nginx/sites-available/wardrobe`، وغيّر `wardrobe.example` للدومين بتاعك، واعمل link في `sites-enabled`. وبعدها:
   `sudo certbot --nginx -d دومينك -d www.دومينك` ثم `sudo nginx -t && sudo systemctl reload nginx`.
8. **أول أدمن:** `cd backend && .venv/bin/python -m app.admin_cli create-user الإيميل --role admin --name "Al-Mutasim Bellah"`. الباسورد بيظهر **مرة واحدة**، فاحفظه في password manager.
9. **الـ backup:** اعمل `/etc/wardrobe/backup.env` (`chmod 600`، ملكية `wardrobe`) وجواه:
   `BACKUP_DB_URL=postgresql://wardrobe_owner:PASS1@127.0.0.1:5432/wardrobe`.
   وبعدها جرّبه مرة: `sudo systemctl start wardrobe-backup && journalctl -u wardrobe-backup -n 20`.
   ويُفضّل نسخة برا السيرفر كمان: اضبط `rclone` وحط `RCLONE_REMOTE`.
10. **الـ firewall:** `sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable`.

### بعد النشر

- **التحديث:** ارفع الكود الجديد، وبعدها `sudo -u wardrobe bash deploy/update.sh`.
- **حالة الموقع:** `curl http://127.0.0.1:8000/ready` من على السيرفر، ولازم يرد `"status":"ok"`. لو `migrations: behind` يبقى `alembic upgrade head` ماتعملش.
- **السجلات:** `journalctl -u wardrobe-api -f` و`journalctl -u wardrobe-web -f`.
- **الاسترجاع:** `deploy/backup/restore.sh <ملف .dump> <رابط داتابيز فاضية> [ملف الصور]`. السكريبت بيرفض يكتب على داتابيز فيها جداول.

### الحماية اللي في ملفات النشر

- **مستخدم الداتابيز:** الموقع بيشتغل بـ `wardrobe_app`. لو حد لقى ثغرة SQL، مش هيقدر يمسح جداول أو يعمل مستخدمين. ولو `.env` فيه superuser، الـ API بيرفض يشتغل في production.
- **الـ API في production بيرفض يقوم** لو `DOLABA_SECRET_KEY` قصير أو افتراضي، أو `DOLABA_COOKIE_SECURE` مش true، أو أي عنوان مش https، أو CORS فيه localhost.
- **nginx بيكتب عنوان الزائر بنفسه** (`X-Forwarded-For $remote_addr`)، وuvicorn بيصدّق الـ header ده من 127.0.0.1 بس. فمحدش يقدر يزوّر عنوانه ويتخطى حد الطلبات.
- **في docker-compose** (على جهازك)، Postgres وRedis بقوا على `127.0.0.1` بس، فمحدش على الـ Wi-Fi يقدر يوصلهم.
- **التحديث الليلي للأسعار** بيشتغل مرة واحدة بس حتى لو فيه أكتر من process، عن طريق PostgreSQL advisory lock.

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
.\.venv\Scripts\python.exe -m app.admin_cli reset-password admin@lamma.local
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

#### دقة البحث بالصورة وسرعته (2026-11-30)

- **الكود:** البحث كله في `app/services/visual_search.py`. الـ API واختبار الدقة الاتنين بيستخدموه، فبيقيسوا نفس الحاجة بالظبط.
- **اختبار الدقة:** `python -m app.vision.evaluate`، وده للقراءة بس. فيه 3 أنواع أسئلة:
  - صورة تانية لنفس المنتج.
  - صورة متعدّلة عشان تشبه صورة موبايل: مقصوصة ومايلة وعلى خلفية زحمة.
  - صورك الحقيقية من `data/eval/visual/cases.csv`.
- **أول نتيجة (226 سؤال، 17 منتج ظاهر):**

  | | R@1 | R@10 |
  |---|---|---|
  | قبل: فلتر القسم الأوتوماتيك | 52% | 54% |
  | بعد: الترتيب بالشبه بس، والقسم اقتراح | **94%** | **99%** |

  الموديل نفسه كان ممتاز من الأول. اللي كان بيضيّع النتيجة إن تخمين القسم كان **فلتر إجباري**: لو التخمين غلط (بيصيب 57% بس)، أو المنتج مالوش قسم، المنتج الصح كان بيختفي خالص.
  دلوقتي التخمين بقى اقتراح ("شكلها: … · اعرض دول بس"). وفيه `CATEGORY_BONUS` لو حبيت تدي القسم وزن خفيف بعدين، وقيمته 0 لأن أي قيمة قللت الدقة في الاختبار.
- **السرعة لما الكتالوج يكبر:**
  - لحد 20 ألف صورة: مقارنة كاملة (exact scan)، ودي دقيقة وسريعة في الحجم ده.
  - أكتر من كده، ومن غير فلتر قسم أو براند: الموقع بياخد أقرب 400 صورة من الـ HNSW index.
  - **اتجرب على 117 ألف صورة:** 47ms بدل 892ms (أسرع 19 مرة)، والنتايج نفسها في 98.6% من الحالات.
  - لو الـ index مالقاش نتايج كفاية، الموقع بيرجع للمقارنة الكاملة لوحده.
- **ملحوظة:** 3 من الـ 17 منتج الظاهرين مالهمش قسم. حطلهم قسم من الأدمن.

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
