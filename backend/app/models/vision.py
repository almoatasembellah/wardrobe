import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk

# Fixed by the column type; changing models with a different size needs a migration.
EMBEDDING_DIM = 768


class ProductImageEmbedding(UUIDPk, Base):
    """One vector per (product image, model). Rebuilt, never edited, when a model changes."""

    __tablename__ = "product_image_embeddings"

    product_image_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_images.id", ondelete="CASCADE")
    )
    # Denormalized so search can filter/group by product without joining images.
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    model: Mapped[str] = mapped_column(String(120))
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))
    # sha256 of the downloaded bytes — detects a changed image behind the same URL.
    image_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("uq_pie_image_model", "product_image_id", "model", unique=True),
        Index("ix_pie_product_model", "product_id", "model"),
        # Approximate nearest-neighbour index for unfiltered search at large catalog sizes.
        Index(
            "ix_pie_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )
