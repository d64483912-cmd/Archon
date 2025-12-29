"""
PostgreSQL infrastructure implementation.

Uses asyncpg with pgvector extension for direct PostgreSQL access.
This is the target backend for self-hosted deployments.
"""

# Lazy import to avoid loading asyncpg when not needed
# from .page_repository import PostgresPageRepository
