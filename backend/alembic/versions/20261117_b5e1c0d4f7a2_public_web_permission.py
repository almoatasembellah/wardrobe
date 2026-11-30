"""allow the temporary 'public_web' collection permission

Revision ID: b5e1c0d4f7a2
Revises: aee7e46c98c6
Create Date: 2026-11-17

Constraint names are wrapped in op.f(): the metadata naming convention would otherwise
prefix them a second time ("ck_brand_sources_ck_brand_sources_…").
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b5e1c0d4f7a2"
down_revision: str | None = "aee7e46c98c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "ck_brand_sources_collection_permission"
BASE = (
    "'unknown', 'public_structured_data', 'permitted_html', 'authorized_feed', "
    "'authorized_api', 'manual_only', 'denied'"
)

# The previous revision created its check constraint under a doubled name on existing
# databases; normalise it so the model and the database agree.
RENAME_DOUBLED = """
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_constraint
             WHERE conname = 'ck_brand_sources_ck_brand_sources_image_usage_basis') THEN
    ALTER TABLE brand_sources RENAME CONSTRAINT
      ck_brand_sources_ck_brand_sources_image_usage_basis TO ck_brand_sources_image_usage_basis;
  END IF;
END $$;
"""


def upgrade() -> None:
    op.execute(RENAME_DOUBLED)
    op.drop_constraint(op.f(NAME), "brand_sources", type_="check")
    op.create_check_constraint(
        op.f(NAME), "brand_sources", f"collection_permission IN ({BASE}, 'public_web')"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE brand_sources SET collection_permission = 'unknown' "
        "WHERE collection_permission = 'public_web'"
    )
    op.drop_constraint(op.f(NAME), "brand_sources", type_="check")
    op.create_check_constraint(op.f(NAME), "brand_sources", f"collection_permission IN ({BASE})")
