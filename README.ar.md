[English](README.md) | العربية

<div dir="rtl">

# Wardrobe · دولاب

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

منصة لاكتشاف الموضة ومقارنة المنتجات — مصر الأول، عربي وإنجليزي.

دولاب بيجمع منتجات براندات موضة كتير في كتالوج واحد تقدر تدوّر فيه، وبيودّي المشتري
لموقع البراند الأصلي. دولاب نفسه مش بيخزّن بضاعة.

**إزاي تستخدم الموقع ولوحة التحكم (بالعربي): [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).**

شوف [`docs/LAMMA-spec-v1.md`](docs/LAMMA-spec-v1.md) للمواصفات المعتمدة للمنتج والجزء التقني،
و[`docs/architecture.md`](docs/architecture.md) عشان تعرف الريبو ده بينفّذها إزاي.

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
2. **ارفع الكود** على `/srv/wardrobe` (git أو zip). **ماترفعش** `.env` بتاع جهازك، ولا `node_modules` أو `.venv`.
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

### صورة المشاركة (Link preview على WhatsApp وFacebook وLinkedIn)

لما حد يبعت لينك الموقع، بيظهر كارت فيه صورة دولاب واسمه والجملة التعريفية، مش كارت فاضي.

- **الصورة:** `frontend/public/og/wardrobe-share.jpg` (مقاس **1200×630** JPEG، لازم أقل من **300 KB** عشان WhatsApp مايتجاهلهاش). اسم البراند والصورة الأساسية في نص الصورة، عشان WhatsApp ساعات بيقص مربع صغير من النص.
- **الـ tags** (`og:*` و`twitter:*`) بتتعمل على السيرفر من `frontend/src/lib/seo.ts`، وكل صفحة عامة بتنادي `shareMeta(...)`. صفحة المنتج بتستخدم أول صورة للمنتج نفسه، وباقي الصفحات بتستخدم الكارت الثابت.
- **لينك الصورة لازم يكون كامل بـ https**، وده بييجي من `DOLABA_SITE_URL` في `.env`. لازم تكون موجودة وقت الـ build (و`deploy/update.sh` بيقراها لوحده).
- **الأيقونات:** `frontend/src/app/favicon.ico` و`icon.svg` و`icon1.png` (32×32) و`apple-icon.png` (180×180 لآيفون). Next.js بيضيفهم للصفحة لوحده.

**تغيير الصورة:** اعمل صورة جديدة بنفس المقاس، وحطها مكان `wardrobe-share.jpg` بنفس الاسم، وبعدها اعمل build/update. اللينك فيه `?v=<وقت تعديل الملف>`، فـ WhatsApp هيجيب الصورة الجديدة لوحده.

**التأكد بعد النشر:**
`curl -A "WhatsApp/2.23.20.0 A" https://دومينك/ar | grep og:` لازم يطلع الـ tags، ولينك `og:image` لازم يرد `200` و`image/jpeg`. وللـ Facebook: [Sharing Debugger](https://developers.facebook.com/tools/debug/).

### الحماية اللي في ملفات النشر

- **مستخدم الداتابيز:** الموقع بيشتغل بـ `wardrobe_app`. لو حد لقى ثغرة SQL، مش هيقدر يمسح جداول أو يعمل مستخدمين. ولو `.env` فيه superuser، الـ API بيرفض يشتغل في production.
- **الـ API في production بيرفض يقوم** لو `DOLABA_SECRET_KEY` قصير أو افتراضي، أو `DOLABA_COOKIE_SECURE` مش true، أو أي عنوان مش https، أو CORS فيه localhost.
- **nginx بيكتب عنوان الزائر بنفسه** (`X-Forwarded-For $remote_addr`)، وuvicorn بيصدّق الـ header ده من 127.0.0.1 بس. فمحدش يقدر يزوّر عنوانه ويتخطى حد الطلبات.
- **في docker-compose** (على جهازك)، Postgres وRedis بقوا على `127.0.0.1` بس، فمحدش على الـ Wi-Fi يقدر يوصلهم.
- **التحديث الليلي للأسعار** بيشتغل مرة واحدة بس حتى لو فيه أكتر من process، عن طريق PostgreSQL advisory lock.

## تقسيم الريبو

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

- `backend/`: الـ API بـ Python وFastAPI (modular monolith) + الـ workers اللي بتسحب المنتجات.
- `app/api/v1/`: الـ API العام (البراندات، المنتجات، الأقسام، البحث، المقارنة، الضغطات).
- `app/models/`: موديلات SQLAlchemy، وهي المرجع لشكل جداول PostgreSQL.
- `app/collectors/`: الـ adapters اللي بتسحب من كل مصدر، وكلها ماشية على عقد `BaseCollector`.
- `app/normalization`: القواميس والـ normalizers (الألوان، الخامات، الأقسام، الأسعار).
- `app/seed/`: البيانات الأساسية للأقسام والألوان والخامات.
- `alembic/`: الـ migrations بتاعة الداتابيز.
- `frontend/`: Next.js + TypeScript + Tailwind، بـ `/ar` (من اليمين للشمال) و`/en` (من الشمال لليمين).
- `docs/`: المواصفات وملاحظات الـ architecture والاتفاقات.
- `deploy/`: ملفات السيرفر: nginx وsystemd ومستخدمين الداتابيز والـ backup/restore وسكريبت التحديث.
- `docker-compose.yml`: PostgreSQL وRedis وMeilisearch على جهازك (على `127.0.0.1` بس).

## تشغيل سريع — VS Code على ويندوز (متظبط خلاص)

افتح Docker Desktop الأول، وبعدين في VS Code افتح 3 terminals (Terminal ← New Terminal،
أو `Ctrl+Shift+5` عشان تقسم). الأوامر بتنادي Python اللي جوه الـ venv على طول، فمش محتاج
تعمل activate ولا تغيّر الـ execution policy.

**Terminal 1 — الداتابيز (مرة مع كل تشغيل للجهاز):**

```powershell
cd E:\WorkShop\Programming\LAMMA
docker compose up -d postgres redis
```

**Terminal 2 — الـ API (سيبه مفتوح):**

```powershell
cd E:\WorkShop\Programming\LAMMA\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --reload
```

استنى لحد ما يظهر `Application startup complete` (حوالي 15 ثانية لحد ما موديل البحث بالصورة يتحمّل).

**Terminal 3 — الموقع (سيبه مفتوح):**

```powershell
cd E:\WorkShop\Programming\LAMMA\frontend
npm run dev
```

وبعدها افتح http://localhost:3100 (الموقع)، وhttp://localhost:3100/admin (لوحة التحكم)،
وhttp://127.0.0.1:8000/docs (توثيق الـ API). توقف أي سيرفر بـ `Ctrl+C`.

**نسيت باسورد الأدمن؟** شغّل من فولدر `backend` (هو ده مكان `.venv`):

```powershell
cd E:\WorkShop\Programming\LAMMA\backend
.\.venv\Scripts\python.exe -m app.admin_cli reset-password you@example.com
```

## التطوير على جهازك

المطلوب: Docker Desktop، وPython 3.10+، وNode 20+.

```bash
cp .env.example .env
docker compose up -d postgres redis
```

الـ Backend:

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

(على ويندوز `activate` زي ما هو، وعلى أي نظام تاني `source .venv/bin/activate`. أمر `seed` بيضيف الأقسام والألوان والخامات وينفع يتعاد من غير تكرار، و`demo` اختياري: كتالوج تجريبي وهمي للتطوير.)

توثيق الـ API بعد كده على http://localhost:8000/docs.

الـ Frontend:

```bash
cd frontend
npm install
npm run dev
```

الموقع على http://localhost:3100 (وبيحوّلك لـ `/ar`). استخدمنا بورت 3100 عشان دولاب مايتخانقش أبدًا مع أي أبلكيشن تاني على 3000.

### لوحة التحكم (Admin)

http://localhost:3100/admin — إدارة البراندات، والمنتجات (التفاصيل، الأسعار، الصور، الخامة)،
والأقسام، ومشاكل جودة البيانات، ومهام السحب، والمستخدمين، وفهرس البحث بالصورة. كل تعديل
بيتسجل في الـ audit log.

اعمل أول حساب (الباسورد بيتعمل لوحده وبيظهر مرة واحدة):

```bash
cd backend
python -m app.admin_cli create-user you@example.com --role admin
python -m app.admin_cli reset-password you@example.com   # if you lose it
```

(الأمر التاني لو ضيّعت الباسورد.)

الأدوار: **admin** (كل حاجة، ومنها المستخدمين والـ audit log)، و**editor** (يعدّل الكتالوج)،
و**viewer** (قراءة بس). برا وضع development، خلّي `DOLABA_SECRET_KEY` قيمة عشوائية طويلة
و`DOLABA_COOKIE_SECURE=true` (HTTPS) — الـ API بيرفض يشتغل من غير secret حقيقي.

**الطلبات (Requests):** فورم "تواصل معانا" / "ضيف البراند بتاعك" في الموقع بيبعت على `POST /api/v1/contact`
(5 مرات في الساعة لكل IP، وفيه خانة honeypot ضد البوتات) وبيظهر في Admin ← **Requests**.

**تصميم الموقع العام:** نظام على طريقة Lumora في `frontend/src/app/site.css` (محصور في
`html.site`، فالأدمن مش بيتأثر)، والـ components في `frontend/src/components/site/`، والنصوص
في `frontend/src/lib/siteCopy.ts`. الـ smooth scrolling بـ Lenis. صور الـ hero دي renders
مؤقتة (`python -m app.seed.hero_images`)؛ بدّل `frontend/public/hero/base.jpg`
و`reveal.jpg` بصورتين حقيقيتين بنفس الكادر.

**إضافة منتجات**

- *من موقع البراند:* Brands ← افتح البراند ← **Sources & product import** ← الصق
  لينك المتجر ← **Detect** (بيشيك على robots.txt ونوع المنصة: Shopify عن طريق
  `/products.json`، والمتاجر التانية عن طريق الـ sitemap وبيانات schema.org) ← اختار صلاحية
  السحب وعلّم على التأكيد إن شروط الموقع بتسمح ← **Import products**.
  المنتجات اللي اتسحبت بتستنى في *review* إلا لو علّمت على "Publish immediately"؛ وتنشرهم كلهم
  من Products (فلتر بالبراند + الحالة *review*) ← **Publish all**. السحب تاني بيحدّث
  الأسعار والتوفر من غير تكرار، وبيحافظ على تعديلاتك اليدوية. التقدم والنتايج
  في **Collection jobs**.
- *بإيدك:* Products ← **+ New product** (البراند، الاسم، القسم، لينك المتجر، المقاسات
  بأسعارها)، وبعدها ارفع الصور من صفحة المنتج.

لوحة التحكم بتوصل للـ API عن طريق الـ proxy بتاع Next.js (`/api/*`، `/media/*` ←
`DOLABA_API_PROXY`، والافتراضي `http://127.0.0.1:8000`) عشان الـ session cookie تفضل first-party.

> **نصيحة للتطوير:** عشان تجرب من موبايل على نفس الـ Wi-Fi، افتح `http://<IP الجهاز ده على الشبكة>:3100`.
> `next.config.ts` بيثق في عناوين الجهاز ده على الشبكة لوحده؛ ولأي اسم host تاني
> ضيفه بـ `DOLABA_DEV_ORIGINS=host1,host2`. ولازم Windows Firewall يسمح لـ Node على
> الشبكات الخاصة (private).

### البحث بالصورة (visual search)

المنتجات بتتطابق بالشبه بين الصور باستخدام موديل
[Marqo FashionSigLIP](https://huggingface.co/Marqo/marqo-fashionSigLIP) المفتوح المصدر، ومتخزنة في
PostgreSQL بـ pgvector. ده تسطيب إضافي اختياري (حوالي 1 GB مع torch للـ CPU بس):

```bash
cd backend
pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m app.seed.demo_images   # optional: silhouettes for the demo catalog
python -m app.vision.indexer     # embeds every product image that has no vector yet
```

(`demo_images` اختياري: صور ظلال للكتالوج التجريبي. و`indexer` بيعمل vector لكل صورة منتج لسه مالهاش.)

- أول مرة الموديل يتحمّل بينزّل الأوزان مرة واحدة (حوالي 800 MB) في الـ cache بتاع Hugging Face.
- الموديل محتاج حوالي 1.5 GB RAM لكل process. ماتشغّلش الـ indexer والـ API شغال
  على جهاز الرام الفاضية فيه قليلة — كل process بيحمّل نسخته.
- بيتعمل index لصور المنتجات **الظاهرة** بس (منتج نشط + براند نشط).
- صور البراند (`brand_feed` / `brand_granted`، وبتتظبط من `DOLABA_EMBEDDABLE_IMAGE_PERMISSIONS`)
  بتدخل دايمًا؛ وصور المتجر (`link_only`) بتدخل طول ما زرار الأدمن
  **Include store photos** شغال (وده الافتراضي).
- الملفات اللي بتنزل بتتحفظ في `backend/media/indexed/` (باسم الـ hash) عشان إعادة البناء تستخدمها
  تاني؛ والموقع لسه بيعرض كل صورة من عنوانها الأصلي. احسب حوالي 1 MB لكل
  صورة.
- **Admin ← Photo search**: أرقام التغطية، و*Index waiting photos*، و*Rebuild everything*،
  والتقدم لحظة بلحظة مع *Stop*، والزراير *Index automatically when a product goes live*
  و*Include store photos* (للأدمن بس). لو الـ auto-index شغال، نشر منتج،
  أو النشر الجماعي، أو تفعيل براند، أو السحب مع "Publish immediately" بيعمل index للصور
  على طول (لو الـ API محمّل الموديل).
- من غير الـ `vision` extra الـ API بيشتغل عادي و`/api/v1/search/image` بيرجّع 503.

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

> **لو بتحدّث داتابيز موجودة على جهازك:** صورة Postgres اتغيرت من
> `postgres:16-alpine` لـ `pgvector/pgvector:pg16`. Alpine (musl) وDebian (glibc) بيرتبوا
> النصوص بشكل مختلف، فالـ indexes اللي اتبنت على الصورة القديمة بتبوظ في صمت على
> الجديدة (الـ unique constraints بتبطل تشتغل). بعد التغيير شغّل مرة واحدة:
> `docker compose exec postgres psql -U dolaba -d dolaba -c "REINDEX DATABASE dolaba;"`

> **نصيحة لويندوز:** استخدم `127.0.0.1` بدل `localhost` في عنوان الـ API. على ويندوز،
> `localhost` بيجرب IPv6 الأول وكل طلب بيستنى حوالي 2 ثانية قبل ما يرجع.

### المتاجر المعمولة بـ JavaScript (قارئ "rendered")

فيه متاجر (واجهات Nuxt/Next/React زي locallyeg.com) بتبعت صفحة فاضية وبتحمّل
المنتج بـ JavaScript. **Detect** بيعرف ده وبيختار الـ adapter اللي اسمه `rendered`: لينكات
المنتجات بتيجي من الـ sitemap (ومنها الـ sitemaps المذكورة في robots.txt والـ sitemap indexes)، و
كل صفحة بتتفتح في Chromium من غير واجهة (headless) وبتتقري بعد ما تخلص تحميل. robots.txt
بيتشيك لكل صفحة، وبين كل صفحة والتانية 3 ثواني على الأقل، والمتصفح بيستخدم الـ User-Agent بتاع دولاب، و
الصور والخطوط والميديا عمرها ما بتنزل (الصور بتاخد placeholder مقاسه 1×1). تسطيب مرة واحدة:

```bash
cd backend
pip install -e ".[render]"
python -m playwright install chromium
```

المتاجر اللي فيها كذا براند: لو الصفحة فيها لينك لبراند، المنتج بيتحط تحت البراند ده (ولو براند جديد
بيبدأ `pending`، ومخفي لحد ما حد من الفريق يفعّله). أي سحب يلاقي 0 منتجات
بيتسجل `failed` ومعاه شرح.

الاختبارات (Tests):

```bash
cd backend && pytest
```

الاختبارات بتشتغل على **داتابيز لوحدها** (`lamma_test`، بتتعمل وتتعملها migrate لوحدها من
`tests/conftest.py`) وبترفض تشتغل على أي داتابيز اسمها مش منتهي بـ `_test`، فعمرها ما
بتلمس داتا الموقع.

</div>
