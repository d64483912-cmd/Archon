"""
Supabase infrastructure implementation.

Uses the Supabase Python client with RPC calls for vector search.
This is the current production backend.
"""

from .code_example_repository import SupabaseCodeExampleRepository
from .page_repository import SupabasePageRepository
from .project_repository import SupabaseProjectRepository
from .project_source_repository import SupabaseProjectSourceRepository
from .settings_repository import SupabaseSettingsRepository
from .source_repository import SupabaseSourceRepository
from .task_repository import SupabaseTaskRepository
from .version_repository import SupabaseVersionRepository

__all__ = [
    "SupabaseCodeExampleRepository",
    "SupabasePageRepository",
    "SupabaseProjectRepository",
    "SupabaseProjectSourceRepository",
    "SupabaseSettingsRepository",
    "SupabaseSourceRepository",
    "SupabaseTaskRepository",
    "SupabaseVersionRepository",
]
