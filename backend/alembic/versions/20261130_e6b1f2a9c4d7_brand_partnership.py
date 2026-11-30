"""brands: paid placement period and a partner discount code

Revision ID: e6b1f2a9c4d7
Revises: d4a8e2c6f913
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e6b1f2a9c4d7"
down_revision: str | None = "d4a8e2c6f913"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Last day (inclusive, Cairo time) the brand's curated placements are paid for.
    op.add_column("brands", sa.Column("sponsored_until", sa.Date(), nullable=True))
    op.add_column("brands", sa.Column("discount_code", sa.String(40), nullable=True))
    op.add_column("brands", sa.Column("discount_note", sa.String(160), nullable=True))
    op.add_column("brands", sa.Column("discount_note_ar", sa.String(160), nullable=True))


def downgrade() -> None:
    op.drop_column("brands", "discount_note_ar")
    op.drop_column("brands", "discount_note")
    op.drop_column("brands", "discount_code")
    op.drop_column("brands", "sponsored_until")
