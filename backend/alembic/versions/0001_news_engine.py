"""Phase 1: colleges, campuses, news engine tables.

Revision ID: 0001
Revises:
Create Date: 2026-12-11
"""
import sqlalchemy as sa
from alembic import op

from app.core.types import EmbeddingType

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "colleges",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(200), nullable=False, unique=True),
    )
    op.create_table(
        "campuses",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("college_id", sa.Integer, sa.ForeignKey("colleges.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.UniqueConstraint("college_id", "name"),
    )
    op.create_index("ix_campuses_college_id", "campuses", ["college_id"])

    op.create_table(
        "sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("credibility_score", sa.Float, nullable=False, server_default="0.6"),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("last_fetched_at", TZ),
        sa.Column("last_error", sa.Text),
    )

    op.create_table(
        "stories",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("summary", sa.Text),
        sa.Column("why_it_matters", sa.Text),
        sa.Column("category", sa.String(40)),
        sa.Column("rank_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("engagement_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("recency_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("credibility_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("relevance_score", sa.Float),
        sa.Column("summarized_at", TZ),
        sa.Column("summary_model", sa.String(80)),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("updated_at", TZ, nullable=False),
    )
    op.create_index("ix_stories_category", "stories", ["category"])
    op.create_index("ix_stories_rank_score", "stories", ["rank_score"])
    op.create_index("ix_stories_created_at", "stories", ["created_at"])

    op.create_table(
        "raw_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_id", sa.Integer, sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_id", sa.String(200)),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("normalized_url", sa.String(1000), nullable=False),
        sa.Column("discussion_url", sa.String(1000)),
        sa.Column("excerpt", sa.Text),
        sa.Column("score", sa.Integer, nullable=False, server_default="0"),
        sa.Column("comments", sa.Integer, nullable=False, server_default="0"),
        sa.Column("published_at", TZ, nullable=False),
        sa.Column("fetched_at", TZ, nullable=False),
        sa.Column("embedding", EmbeddingType()),
        sa.Column("embedding_model", sa.String(60)),
        sa.UniqueConstraint("source_id", "normalized_url"),
    )
    op.create_index("ix_raw_items_source_id", "raw_items", ["source_id"])
    op.create_index("ix_raw_items_normalized_url", "raw_items", ["normalized_url"])
    op.create_index("ix_raw_items_published_at", "raw_items", ["published_at"])

    op.create_table(
        "story_items",
        sa.Column("story_id", sa.Integer, sa.ForeignKey("stories.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("raw_item_id", sa.Integer, sa.ForeignKey("raw_items.id", ondelete="CASCADE"),
                  primary_key=True, unique=True),
    )

    op.create_table(
        "telegram_subscribers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("chat_id", sa.String(64), nullable=False, unique=True),
        sa.Column("username", sa.String(120)),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", TZ, nullable=False),
    )

    op.create_table(
        "job_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("job", sa.String(60), nullable=False),
        sa.Column("started_at", TZ, nullable=False),
        sa.Column("finished_at", TZ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("items_fetched", sa.Integer, nullable=False, server_default="0"),
        sa.Column("items_new", sa.Integer, nullable=False, server_default="0"),
        sa.Column("duplicates_merged", sa.Integer, nullable=False, server_default="0"),
        sa.Column("stories_summarized", sa.Integer, nullable=False, server_default="0"),
        sa.Column("summary_seconds", sa.Float, nullable=False, server_default="0"),
        sa.Column("errors", sa.Text),
    )

    if bind.dialect.name == "postgresql":
        # Approximate-nearest-neighbour index for dedup / later similarity search.
        op.execute(
            "CREATE INDEX ix_raw_items_embedding ON raw_items "
            "USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    for table in ["job_runs", "telegram_subscribers", "story_items", "raw_items", "stories", "sources",
                  "campuses", "colleges"]:
        op.drop_table(table)
