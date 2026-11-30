"""image embeddings for visual search

Revision ID: c3a1e7d90f12
Revises: 9b49a75fe5ab
Create Date: 2026-11-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c3a1e7d90f12"
down_revision: str | None = "9b49a75fe5ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "product_image_embeddings",
        sa.Column("product_image_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("embedding", Vector(768), nullable=False),
        sa.Column("image_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["product_image_id"],
            ["product_images.id"],
            name=op.f("fk_product_image_embeddings_product_image_id_product_images"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_product_image_embeddings_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_image_embeddings")),
    )
    op.create_index(
        "uq_pie_image_model",
        "product_image_embeddings",
        ["product_image_id", "model"],
        unique=True,
    )
    op.create_index(
        "ix_pie_product_model", "product_image_embeddings", ["product_id", "model"], unique=False
    )
    op.create_index(
        "ix_pie_embedding_hnsw",
        "product_image_embeddings",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_pie_embedding_hnsw", table_name="product_image_embeddings")
    op.drop_index("ix_pie_product_model", table_name="product_image_embeddings")
    op.drop_index("uq_pie_image_model", table_name="product_image_embeddings")
    op.drop_table("product_image_embeddings")
    # The extension is left installed; other objects may depend on it.
