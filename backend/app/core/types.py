"""Portable column types.

`EmbeddingType` is a pgvector `vector(n)` on PostgreSQL and a JSON list on
SQLite, so the same models work in production and in fast unit tests.
"""
from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings


class EmbeddingType(TypeDecorator):
    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector(get_settings().embedding_dim))
        return dialect.type_descriptor(JSON())

    def process_result_value(self, value, dialect):
        # pgvector returns a numpy array; normalise to a plain list everywhere.
        if value is None:
            return None
        return [float(x) for x in value]
