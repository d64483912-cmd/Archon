"""
Supabase infrastructure implementation.

Uses the Supabase Python client with RPC calls for vector search.
This is the current production backend.
"""

from .code_example_repository import SupabaseCodeExampleRepository
from .page_repository import SupabasePageRepository
from .settings_repository import SupabaseSettingsRepository
from .source_repository import SupabaseSourceRepository
from .version_repository import SupabaseVersionRepository

__all__ = [
    "SupabaseCodeExampleRepository",
    "SupabasePageRepository",
    "SupabaseSettingsRepository",
    "SupabaseSourceRepository",
    "SupabaseVersionRepository",
]
