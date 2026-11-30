"""Allowed values for status-like columns.

Stored as VARCHAR + CHECK constraint (see docs/architecture.md §2). Adding a value means
editing the tuple here and writing a migration that replaces the CHECK constraint.
"""

BRAND_STATUSES = ("pending", "verified", "active", "inactive")

SOURCE_TYPES = ("website", "instagram", "feed", "api", "directory", "manual")

# What we are allowed to do with a source. Extraction success is NOT permission (spec §11).
COLLECTION_PERMISSIONS = (
    "unknown",  # not yet assessed — collection must not run
    "public_structured_data",  # public schema.org / platform JSON, terms reviewed
    "permitted_html",  # HTML extraction allowed by terms / robots
    "authorized_feed",  # brand supplied a feed
    "authorized_api",  # brand granted API access
    "public_web",  # TEMPORARY: public pages only, no brand agreement yet (robots.txt honoured)
    "manual_only",  # data entered by staff only
    "denied",  # brand or terms forbid collection
)

PRODUCT_STATUSES = ("active", "unavailable", "review", "removed")

GENDERS = ("men", "women", "kids", "unisex")

# Spec §3.3: Available / Unavailable / Unknown.
AVAILABILITY = ("available", "unavailable", "unknown")

VERIFICATION_STATUSES = ("extracted", "reviewed", "brand_verified")

ATTRIBUTE_DATA_TYPES = ("text", "number", "boolean", "enum")

IMAGE_ROLES = ("main", "gallery", "swatch")

# Spec §5.5 rule 8: images require a documented usage basis.
IMAGE_USAGE_PERMISSIONS = ("unknown", "link_only", "brand_feed", "brand_granted", "denied")

CRAWL_JOB_TYPES = ("discover", "extract", "refresh", "validate_links")

CRAWL_JOB_STATUSES = ("queued", "running", "succeeded", "partial", "failed", "cancelled")

DQ_ISSUE_TYPES = (
    "missing_attribute",
    "invalid_price",
    "broken_link",
    "duplicate_candidate",
    "stale_record",
    "low_confidence",
    "manual_review",
)

DQ_SEVERITIES = ("low", "medium", "high", "critical")

DQ_STATUSES = ("open", "in_progress", "resolved", "dismissed")
