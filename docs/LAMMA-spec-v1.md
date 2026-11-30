# LAMMA
## Product Requirements & Engineering Specification
**Version:** 1.0  
**Date:** 17 November 2026  
**Status:** Approved for MVP Planning  
**Product Category:** Fashion Discovery & Product Comparison Platform  
**Initial Market:** Egypt  
**Languages:** Arabic & English  
**Design Direction:** Premium Minimal — Black / White / Neutral  
**Platform Strategy:** Responsive Web First, Mobile App Later

---

# 1. Executive Summary

LAMMA is a fashion discovery and product comparison platform designed to aggregate fashion brands and products from multiple online stores into one searchable destination.

The platform will initially focus on Egyptian brands, followed by international brands selling in Egypt.

Users will be able to discover products, search across different stores, filter by product attributes, compare alternatives, and visit the original retailer to complete their purchase.

LAMMA will not operate as a traditional inventory-owning retailer during its initial phase. It will operate as a product discovery and referral platform.

### Product Vision

Make discovering and comparing fashion products across multiple brands effortless.

### Mission

Bring fragmented fashion product information into one organized, searchable, and reliable platform.

### Primary Competitive Advantages

1. Broad and continuously expanding product coverage.
2. Accurate, normalized product attributes.
3. Cross-brand product discovery.
4. Advanced search and filtering.
5. Reliable product links and price freshness.
6. Arabic and English shopping experiences.

---

# 2. Product Scope

## 2.1 Target Categories

| Main Category | Subcategories |
|---|---|
| Clothing | T-shirts, Shirts, Trousers, Jeans, Dresses, Jackets, Hoodies, Sportswear |
| Shoes | Sneakers, Formal Shoes, Boots, Sandals, Heels |
| Bags | Handbags, Backpacks, Crossbody, Travel Bags |
| Accessories | Watches, Jewelry, Belts, Wallets, Sunglasses, Hats |

The category taxonomy must be configurable through the administration dashboard.

## 2.2 Target Audience

- Men shopping for clothing and accessories.
- Women discovering fashion products and new brands.
- Parents shopping for children's clothing.
- Price-conscious shoppers comparing alternatives.
- Fashion enthusiasts discovering independent brands.

## 2.3 Supported Markets

**Phase 1:** Egyptian-origin brands.

**Phase 2:** International brands with products available in Egypt.

Each brand must have a country-of-origin attribute separate from its selling market.

## 2.4 Languages and Currency

- Arabic (RTL).
- English (LTR).
- Egyptian Pound (EGP) as the initial display currency.
- Original product currency stored where relevant.
- Bilingual product categories and attributes.

---

# 3. Functional Requirements – PRD

## 3.1 Homepage

The homepage should contain:

1. Brand identity and navigation.
2. Main product search.
3. Featured categories.
4. Trending products.
5. Newly discovered brands.
6. Popular Egyptian brands.
7. Curated product collections.
8. Recently added products.
9. Footer with company and policy information.

The homepage should prioritize product discovery rather than promotional banners.

## 3.2 Search Engine

Users must be able to search using:

- Product name.
- Brand name.
- Product category.
- Descriptive keywords.
- Material.
- Color.
- Arabic and English terms.

Examples:

- Black cotton T-shirt.
- Linen shirt under EGP 1,000.
- شنطة جلد بني.
- حذاء رياضي رجالي.

Search should support spelling variations, Arabic/English terminology mapping, and relevant ranking.

## 3.3 Product Filtering

| Filter | Expected Behavior |
|---|---|
| Category | Single or multiple selection |
| Brand | Multiple selection |
| Gender | Men / Women / Kids / Unisex |
| Price | Minimum and maximum |
| Material | Cotton / Linen / Leather / Polyester etc. |
| Color | Standardized color values |
| Size | Category-specific sizes |
| Availability | Available / Unavailable / Unknown |
| Discount | Discounted products |
| Sorting | Price, newest, relevance |

Filters must update results without requiring a full page reload.

The system should not display unsupported product attributes as confirmed facts.

## 3.4 Product Cards

Every product card should support:

- Main product image.
- Product name.
- Brand name.
- Current price.
- Original price, when verified.
- Discount percentage, when applicable.
- Available colors and sizes, when known.
- Product availability status.
- Last checked timestamp.
- View Product action.
- Favorite action in a later release.

## 3.5 Product Details

Each product details page should include:

- Product gallery.
- Product title.
- Brand information.
- Price and currency.
- Description.
- Material.
- Color.
- Sizes.
- Availability.
- Last verified price.
- Original store link.
- Similar products.
- Alternative products from other brands.

## 3.6 Product Comparison

Users can select multiple products and compare:

- Price.
- Brand.
- Material.
- Color.
- Product type.
- Available sizes.
- Availability.
- Product specifications.

The comparison feature must distinguish missing information from negative values.

## 3.7 Brand Directory

Each brand profile should contain:

- Brand name.
- Logo.
- Official website.
- Social links.
- Country of origin.
- Product categories.
- Short description.
- Number of active products.
- Verification status.

## 3.8 External Store Redirect

The initial purchase flow will redirect users to the original brand website.

Every outbound product click should be recorded with:

- Product ID.
- Brand ID.
- Session or anonymous visitor identifier.
- Timestamp.
- Source page.
- Campaign parameters where applicable.

No purchase conversion should be claimed unless the retailer or affiliate partner provides confirmation.

## 3.9 Administration Dashboard

The admin panel is a critical component, not an optional feature.

### Brand Management

- Add and edit brands.
- Verify official websites.
- Manage brand categories.
- Manage brand sources.
- Activate or deactivate brand profiles.

### Product Management

- Search products.
- Edit product attributes.
- Review extracted products.
- Merge duplicates.
- Mark products unavailable.
- Correct prices and images.
- Review source information.

### Data Collection Management

- View crawl jobs.
- Monitor errors.
- Retry failed jobs.
- Manage source configurations.
- View extraction statistics.
- Configure update schedules.

### Data Quality Management

- Missing attributes.
- Invalid prices.
- Broken links.
- Duplicate candidates.
- Stale product records.
- Products requiring manual review.

---

# 4. Non-Functional Requirements

| Requirement | Initial Target |
|---|---|
| Responsive design | Mobile, tablet, desktop |
| Search response | P95 under 500 ms after indexing |
| Main page loading | Target LCP under 2.5 seconds |
| API availability | Target 99.5% monthly |
| Security | HTTPS, RBAC, secure secrets |
| Database backups | Automated daily backups |
| Accessibility | WCAG 2.2 AA target |
| Localization | Full RTL/LTR support |
| SEO | SSR and indexable category/brand pages |
| Scalability | Background processing and horizontal worker scaling |

These are engineering targets to validate under actual workload, not guaranteed performance figures.

---

# 5. Database Schema – PostgreSQL

## 5.1 Database Design Principles

- Use UUID primary keys.
- Store prices as DECIMAL, never floating-point.
- Keep product identity separate from product variants.
- Store source provenance for every collected record.
- Preserve price history.
- Support multiple sources for the same product.
- Separate brand country from selling country.
- Track timestamps and data quality.
- Use soft deletion where historical integrity matters.

## 5.2 Core Tables

### A. brands

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| name | VARCHAR | Brand name |
| slug | VARCHAR | URL identifier |
| description | TEXT | Brand description |
| country_of_origin | CHAR(2) | ISO country code |
| logo_url | TEXT | Brand logo reference |
| website_url | TEXT | Official website |
| status | ENUM | pending / verified / active / inactive |
| verification_method | VARCHAR | Verification source |
| created_at | TIMESTAMP | Creation |
| updated_at | TIMESTAMP | Last update |

### B. brand_sources

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| brand_id | UUID | Related brand |
| source_type | VARCHAR | website / instagram / feed / directory |
| source_url | TEXT | Source URL |
| is_official | BOOLEAN | Official source flag |
| collection_permission | VARCHAR | Permission or access status |
| last_checked_at | TIMESTAMP | Last verification |

### C. categories

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| parent_id | UUID | Parent category |
| name_en | VARCHAR | English name |
| name_ar | VARCHAR | Arabic name |
| slug | VARCHAR | Category slug |
| is_active | BOOLEAN | Active status |

### D. products

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| brand_id | UUID | Brand |
| category_id | UUID | Main category |
| name | VARCHAR | Product name |
| description | TEXT | Description |
| slug | VARCHAR | SEO slug |
| gender | VARCHAR | men / women / kids / unisex |
| status | VARCHAR | active / unavailable / review / removed |
| created_at | TIMESTAMP | Creation |
| updated_at | TIMESTAMP | Last update |

### E. product_sources

This table is essential because the same product may appear in multiple sources.

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| product_id | UUID | Canonical product |
| brand_id | UUID | Related brand |
| source_id | UUID | Collection source |
| external_product_id | VARCHAR | Store product ID |
| product_url | TEXT | Original product URL |
| source_title | TEXT | Original title |
| source_description | TEXT | Original description |
| source_hash | VARCHAR | Change detection |
| last_seen_at | TIMESTAMP | Last discovery |
| last_checked_at | TIMESTAMP | Last validation |

### F. product_variants

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| product_id | UUID | Related product |
| sku | VARCHAR | SKU |
| size | VARCHAR | Size |
| color_id | UUID | Color |
| price | DECIMAL(12,2) | Current price |
| currency | CHAR(3) | Currency code |
| availability | VARCHAR | Availability status |
| updated_at | TIMESTAMP | Last update |

### G. attributes

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| name_en | VARCHAR | Attribute name |
| name_ar | VARCHAR | Arabic name |
| data_type | VARCHAR | text / number / boolean / enum |
| is_filterable | BOOLEAN | Filter availability |

### H. product_attribute_values

| Column | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| product_id | UUID | Product |
| attribute_id | UUID | Attribute |
| value_text | TEXT | Text value |
| value_number | DECIMAL | Numeric value |
| confidence | DECIMAL | Extraction confidence |
| verification_status | VARCHAR | extracted / reviewed / brand_verified |
| source_id | UUID | Data provenance |

### I. colors

- id
- name_en
- name_ar
- hex_code
- normalized_family

### J. product_images

- id
- product_id
- source_id
- image_url
- image_hash
- image_role
- usage_permission_status
- created_at

### K. price_history

- id
- product_variant_id
- price
- currency
- availability
- recorded_at

### L. crawl_jobs

- id
- source_id
- job_type
- status
- started_at
- finished_at
- products_discovered
- products_processed
- error_count
- error_summary

### M. data_quality_reviews

- id
- product_id
- issue_type
- severity
- status
- assigned_to
- resolution_notes
- created_at

### N. outbound_clicks

- id
- product_id
- brand_id
- anonymous_session_id
- referrer_page
- clicked_at

## 5.3 Additional Tables

Later modules should introduce:

- users
- user_favorites
- comparison_sessions
- brand_accounts
- brand_subscriptions
- affiliate_partners
- affiliate_clicks
- search_analytics
- collection_permissions
- audit_logs

These should not delay the initial catalog and discovery functionality.

## 5.4 Database Relationships

```mermaid
erDiagram
    BRANDS ||--o{ PRODUCTS : owns
    BRANDS ||--o{ BRAND_SOURCES : has
    CATEGORIES ||--o{ PRODUCTS : classifies
    PRODUCTS ||--o{ PRODUCT_VARIANTS : contains
    PRODUCTS ||--o{ PRODUCT_SOURCES : discovered_from
    BRAND_SOURCES ||--o{ CRAWL_JOBS : generates
    PRODUCT_SOURCES ||--o{ PRICE_HISTORY : tracks
    PRODUCTS ||--o{ PRODUCT_IMAGES : has
    PRODUCTS ||--o{ PRODUCT_ATTRIBUTE_VALUES : has
    ATTRIBUTES ||--o{ PRODUCT_ATTRIBUTE_VALUES : defines
    COLORS ||--o{ PRODUCT_VARIANTS : identifies
    PRODUCTS ||--o{ OUTBOUND_CLICKS : receives
```

## 5.5 Important Database Rules

1. A product can have multiple variants.
2. Each variant can have a different price and availability.
3. One canonical product can have multiple source records.
4. Never overwrite price history.
5. Preserve source data separately from normalized data.
6. Missing material information must remain NULL, not be guessed.
7. A brand can exist without an active website.
8. Product images require a documented usage basis.
9. Unique constraints should prevent duplicate external product IDs within the same source.
10. Search indexing must be asynchronous and recoverable.

---

# 6. System Architecture

## 6.1 Recommended Stack

| Component | Technology |
|---|---|
| Frontend | Next.js + TypeScript |
| UI | Tailwind CSS |
| Backend API | Python + FastAPI |
| Database | PostgreSQL / Supabase |
| Search | Meilisearch |
| Crawling | Python + HTTPX + BeautifulSoup |
| Browser Automation | Playwright, only where needed |
| Task Queue | Celery |
| Queue Broker | Redis |
| Image Storage | Supabase Storage or S3-compatible storage |
| Monitoring | Sentry + structured logging |
| Analytics | PostHog |
| Frontend Hosting | Vercel |
| Worker Hosting | Container-based cloud infrastructure |

## 6.2 Architectural Pattern

Start with a modular monolith and independently deployable background workers.

Do not start with a large microservices architecture.

### Main Modules

1. Identity and Access.
2. Brand Management.
3. Product Catalog.
4. Search and Discovery.
5. Product Comparison.
6. Data Collection.
7. Data Normalization.
8. Data Quality.
9. Analytics.

### High-Level Architecture

```mermaid
flowchart TD
    U[Website Users] --> F[Next.js Frontend]
    F --> API[FastAPI Backend]
    API --> DB[(PostgreSQL)]
    API --> S[Meilisearch]
    API --> A[Analytics]
    SRC[Brand Websites and Feeds] --> C[Collection Workers]
    C --> Q[Redis Queue]
    Q --> W[Processing Workers]
    W --> N[Normalization and Validation]
    N --> DB
    DB --> I[Search Indexer]
    I --> S
    W --> M[Monitoring and Logs]
    API --> M
```

## 6.3 API Structure

Initial API namespaces:

```text
/api/v1/brands
/api/v1/products
/api/v1/categories
/api/v1/search
/api/v1/compare
/api/v1/collections
/api/v1/admin/brands
/api/v1/admin/products
/api/v1/admin/sources
/api/v1/admin/crawl-jobs
/api/v1/admin/data-quality
/api/v1/analytics
```

Example endpoints:

```http
GET /api/v1/products
GET /api/v1/products/{id}
GET /api/v1/brands
GET /api/v1/brands/{slug}
GET /api/v1/search?q=black+cotton+tshirt
GET /api/v1/compare?products=id1,id2
POST /api/v1/admin/crawl-jobs
```

All admin APIs require authenticated authorization and role checks.

---

# 7. Data Collection Pipeline

## 7.1 Objective

Build an extensible data acquisition system capable of discovering brands, identifying eligible sources, collecting product information, normalizing attributes, and keeping product records updated.

## 7.2 Pipeline Stages

### Stage 1: Brand Discovery

Sources:
- Public brand directories.
- Search engine discovery.
- Public brand websites.
- Public social profiles.
- Brand submissions.
- Manually researched lists.

Output:
A preliminary brand record with its source and discovery timestamp.

### Stage 2: Brand Verification

Check:
- Website accessibility.
- Official brand identity.
- Country of origin.
- Categories.
- Website ownership or official social references.
- Whether the brand is active.

A discovered brand must not automatically become verified.

### Stage 3: Source Assessment

For each website, identify:

- E-commerce platform.
- Public product feeds.
- Structured product data.
- Available APIs.
- Product page patterns.
- Access restrictions.
- Collection permission status.

### Stage 4: Adapter Selection

Prioritize:

1. Authorized API.
2. Authorized XML / CSV / product feed.
3. Structured product data.
4. Permitted HTML extraction.
5. Browser automation where technically and legally appropriate.
6. Manual data entry for unsupported sources.

### Stage 5: Product Extraction

Collect where available:

- External product ID.
- Product name.
- Description.
- Product URL.
- Brand.
- Category.
- Price.
- Currency.
- Variants.
- Sizes.
- Colors.
- Material.
- Availability.
- Image references.
- Source timestamp.

### Stage 6: Normalization

Examples:

| Raw Data | Normalized Value |
|---|---|
| Black / Jet Black / Noir | Black |
| Cotton 100% / Pure Cotton | Cotton |
| Tee / T-Shirt | T-Shirt |
| EGP / LE | EGP |

Preserve original values alongside normalized values.

### Stage 7: Deduplication

Use:
- Brand ID.
- External product ID.
- Canonical URL.
- SKU.
- Product title similarity.
- Image similarity where authorized.

Do not automatically merge products solely because their titles are similar.

### Stage 8: Data Quality

Assign a confidence score based on field-level evidence.

Suggested interpretation:

- High: Explicitly supplied by the brand or authoritative feed.
- Medium: Extracted from a structured product page.
- Low: Inferred from ambiguous text or incomplete metadata.

Low-confidence attributes should not be presented as verified facts.

### Stage 9: Database Storage

Store raw source records, normalized products, variants, and extraction history.

### Stage 10: Search Indexing

Index approved product records and update the search engine asynchronously.

### Stage 11: Scheduled Refresh

Use configurable schedules depending on the source:

- High-change sources: more frequent checks.
- Medium-change sources: daily checks.
- Low-change sources: weekly checks.

These are initial scheduling policies, subject to retailer limits and actual price-change behavior.

### Stage 12: Monitoring

Monitor:
- Failed jobs.
- Broken websites.
- Missing prices.
- Product count changes.
- Extraction success.
- Duplicate rate.
- Stale records.

## 7.3 Data Collector Architecture

Use a common interface for all source adapters.

```python
class BaseCollector:

    def discover_products(self, source):
        raise NotImplementedError

    def extract_product(self, product_url):
        raise NotImplementedError

    def normalize_product(self, raw_data):
        raise NotImplementedError

    def validate_product(self, product):
        raise NotImplementedError
```

Each adapter should implement the same contract.

Example modules:

```text
collectors/
    base.py
    shopify.py
    woocommerce.py
    structured_data.py
    html_parser.py
    manual_import.py
    feed_import.py
```

The implementation must respect source-specific access permissions and rate limits.

## 7.4 Failure Handling

- Retry temporary network failures.
- Use exponential backoff.
- Avoid infinite retry loops.
- Maintain job logs.
- Quarantine invalid records.
- Notify administrators of repeated source failures.
- Preserve the last known product record when a source becomes temporarily unavailable.

---

# 8. Admin Dashboard – Initial Requirements

The dashboard will be the operating center of LAMMA.

## Dashboard Overview

Metrics:
- Total discovered brands.
- Verified brands.
- Active brands.
- Total products.
- Active products.
- Pending reviews.
- Collection success rate.
- Broken product links.
- Last successful synchronization.

## Brand Management

Filters:
- Country.
- Status.
- Category.
- Source.
- Verification status.

Actions:
- Add.
- Edit.
- Verify.
- Disable.
- Open official website.

## Product Management

Filters:
- Brand.
- Category.
- Price range.
- Status.
- Missing attributes.
- Last update.

Actions:
- Edit.
- Approve.
- Reject.
- Merge duplicates.
- Mark unavailable.

## Collection Management

Display:
- Source name.
- Job status.
- Start time.
- Completion time.
- Discovered records.
- Processed records.
- Errors.
- Retry action.

---

# 9. Security, Compliance & Data Governance

This section is mandatory.

## Security

- HTTPS everywhere.
- Role-based admin access.
- Secure secret management.
- Database access restrictions.
- Input validation.
- API rate limiting.
- Audit logging for admin changes.
- Regular backups.
- Dependency vulnerability monitoring.

## Data Governance

- Track the origin of each data field.
- Record collection timestamps.
- Maintain source-specific permissions.
- Respect website terms and access restrictions.
- Do not bypass authentication or anti-bot protections.
- Do not collect personal or private information.
- Respect image copyrights and licensing.
- Provide a process for brand correction and removal requests.

## Product Accuracy

LAMMA must clearly distinguish:

- Last observed price.
- Verified price.
- Historical price.
- Unavailable product.
- Unknown availability.

The system must never display a stale price as a live confirmed price.

---

# 10. Development Backlog – First 90 Days

## Phase 1: Foundation (Days 1–15)

### Project Setup
- [ ] Create GitHub repository.
- [ ] Configure development, staging and production environments.
- [ ] Define coding conventions.
- [ ] Configure CI/CD.
- [ ] Configure environment secrets.
- [ ] Create technical documentation.

### Database
- [ ] Create PostgreSQL database.
- [ ] Implement core schema.
- [ ] Create migrations.
- [ ] Add indexes.
- [ ] Add constraints.
- [ ] Seed category taxonomy.
- [ ] Seed colors and materials dictionaries.

### Brand Research
- [ ] Collect initial brand directories.
- [ ] Import discovered brands.
- [ ] Identify official websites.
- [ ] Remove obvious duplicate records.
- [ ] Assign verification status.
- [ ] Build source assessment sheet.

### Design
- [ ] Approve LAMMA wordmark direction.
- [ ] Define color tokens.
- [ ] Define typography.
- [ ] Design navigation.
- [ ] Design homepage wireframe.
- [ ] Design product card.
- [ ] Design filter panel.

**Deliverable:** Running development environment, database foundation, initial brand inventory, and approved design system.

## Phase 2: Data Engine Foundation (Days 16–30)

### Source Discovery
- [ ] Implement brand import.
- [ ] Implement website validation.
- [ ] Detect common e-commerce technologies where possible.
- [ ] Build source registry.
- [ ] Add permission status management.

### Collection
- [ ] Build BaseCollector.
- [ ] Build structured-data extractor.
- [ ] Build authorized feed importer.
- [ ] Build selected e-commerce adapters.
- [ ] Implement product extraction.
- [ ] Implement error handling.

### Data Processing
- [ ] Normalize categories.
- [ ] Normalize colors.
- [ ] Normalize materials.
- [ ] Normalize sizes.
- [ ] Implement price parsing.
- [ ] Implement product validation.
- [ ] Implement initial deduplication.

**Deliverable:** Working collection pipeline tested on a representative group of approved sources.

## Phase 3: Catalog & Website (Days 31–50)

### Backend
- [ ] Brand APIs.
- [ ] Product APIs.
- [ ] Category APIs.
- [ ] Search API.
- [ ] Product detail API.
- [ ] Outbound click tracking.

### Frontend
- [ ] Homepage.
- [ ] Navigation.
- [ ] Brand directory.
- [ ] Brand profile.
- [ ] Product listing.
- [ ] Product details.
- [ ] Responsive layouts.
- [ ] Arabic and English localization.

### Data
- [ ] Import approved brand records.
- [ ] Import initial products.
- [ ] Verify product links.
- [ ] Generate product indexes.

**Deliverable:** First usable LAMMA website with a real product catalog.

## Phase 4: Search & Administration (Days 51–70)

### Search
- [ ] Integrate Meilisearch if required by benchmark results.
- [ ] Implement product search.
- [ ] Implement brand search.
- [ ] Implement category filtering.
- [ ] Implement brand filtering.
- [ ] Implement price filtering.
- [ ] Implement color filtering.
- [ ] Implement material filtering.
- [ ] Implement size filtering.
- [ ] Implement sorting.

### Comparison
- [ ] Product selection.
- [ ] Comparison interface.
- [ ] Comparison data normalization.
- [ ] Missing-value handling.

### Admin
- [ ] Admin authentication.
- [ ] Brand management.
- [ ] Product management.
- [ ] Source management.
- [ ] Crawl job dashboard.
- [ ] Data quality review.
- [ ] Manual product correction.

**Deliverable:** Searchable, filterable and administrable MVP.

## Phase 5: Quality, Scale & Launch (Days 71–90)

### Data Expansion
- [ ] Expand eligible brand sources.
- [ ] Add collection adapters based on source priority.
- [ ] Schedule periodic collection.
- [ ] Improve duplicate detection.
- [ ] Improve attribute completeness.
- [ ] Monitor source reliability.

### Product Quality
- [ ] Verify outbound links.
- [ ] Test price freshness.
- [ ] Test unavailable products.
- [ ] Test image loading.
- [ ] Test search relevance.

### Performance & Security
- [ ] Load testing.
- [ ] Database query optimization.
- [ ] Image optimization.
- [ ] API rate limiting.
- [ ] Security review.
- [ ] Backup and restore testing.

### Launch
- [ ] Production deployment.
- [ ] Configure domain.
- [ ] Configure analytics.
- [ ] Configure error monitoring.
- [ ] Publish privacy policy.
- [ ] Publish terms of use.
- [ ] Run beta testing.
- [ ] Collect user feedback.

**Deliverable:** Public beta launch of LAMMA.

---

# 11. 90-Day Success Metrics

These are initial planning targets, not guaranteed results.

| KPI | Target |
|---|---:|
| Discovered brand records | 1,000+ |
| Verified brand profiles | 500+ |
| Active product listings | 10,000–20,000 |
| Valid outbound product URLs | 95%+ |
| Core attribute completeness | 80%+ |
| Duplicate product rate | Below 3% |
| Scheduled collection success | 90%+ |
| Search P95 response | Under 500 ms |

Important distinctions:

- Discovered brands are not necessarily verified brands.
- Verified brands are not necessarily active retailers.
- Product listings are not necessarily unique products.
- Successful extraction does not mean brand permission has been granted.
- Search performance must be measured using realistic test datasets.

---

# 12. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Incomplete brand data | Multiple discovery sources |
| Website structure changes | Adapter monitoring |
| Stale prices | Scheduled refresh and timestamps |
| Duplicate products | Source identifiers and matching |
| Inaccurate material classification | Confidence and manual review |
| Image licensing issues | Permission tracking |
| High crawling costs | Source prioritization |
| Search quality issues | Search relevance testing |
| Competitor pressure | Better coverage and data quality |
| Operational overload | Automated review queues |

---

# 13. Future Roadmap

After the initial MVP:

### Phase 2
- Brand self-service portal.
- Brand product integrations.
- Affiliate tracking.
- Advanced analytics.
- Favorites and user accounts.

### Phase 3
- Personalized recommendations.
- AI visual product search.
- Product similarity matching.
- Price-drop notifications.
- Mobile application.

### Phase 4
- International market expansion.
- Additional lifestyle categories.
- Direct brand partnerships.
- More advanced commerce integrations.

---

# 14. Definition of MVP Completion

LAMMA MVP is considered complete when:

1. An administrator can create and manage brands.
2. Approved sources can be processed by the collection engine.
3. Extracted products are normalized and stored.
4. Products are searchable.
5. Users can filter by the core attributes.
6. Users can compare products.
7. Users can visit original retailer pages.
8. Admins can review and correct extracted data.
9. The website supports Arabic and English.
10. The production deployment is stable and monitored.

---

# 15. Final Engineering Decisions

The following decisions are approved as the initial project baseline:

| Area | Decision |
|---|---|
| Product name | LAMMA |
| Design | Premium Minimal |
| Market | Egypt First |
| Platform | Responsive Website |
| Backend | Python / FastAPI |
| Frontend | Next.js / TypeScript |
| Database | PostgreSQL |
| Search | Meilisearch when justified |
| Collection | Modular Python collectors |
| Processing | Background workers |
| Architecture | Modular Monolith |
| Initial commerce | External retailer redirect |
| Admin | Custom internal dashboard |
| Mobile | Future phase |
| Primary objective | Product and brand coverage |

**Project principle:**

Build the data infrastructure as a core product asset, not as a temporary scraping script.

LAMMA's long-term value will come from its ability to discover, organize, validate and continuously update fashion product information across a fragmented retail market.

**End of Specification – Version 1.0**
