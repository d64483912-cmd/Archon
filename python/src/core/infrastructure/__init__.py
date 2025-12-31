"""
Infrastructure layer - Concrete implementations.

This layer contains the actual implementations of domain interfaces.
Each subdirectory contains a specific backend implementation:

    - supabase/: Supabase client with RPC for vector search
    - postgres/: PostgreSQL with asyncpg and pgvector
    - memory/: In-memory implementation for testing
"""

# Implementations are imported on-demand via the container
# to avoid loading unnecessary dependencies
