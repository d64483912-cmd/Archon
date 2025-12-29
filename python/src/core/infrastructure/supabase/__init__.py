"""
Supabase infrastructure implementation.

Uses the Supabase Python client with RPC calls for vector search.
This is the current production backend.
"""

from .page_repository import SupabasePageRepository

__all__ = ["SupabasePageRepository"]
