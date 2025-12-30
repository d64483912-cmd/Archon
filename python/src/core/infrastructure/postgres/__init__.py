"""
PostgreSQL infrastructure implementation.

Uses asyncpg with pgvector extension for direct PostgreSQL access.
This is the target backend for self-hosted deployments.
"""

from .page_repository import PostgresPageRepository

__all__ = ["PostgresPageRepository"]
