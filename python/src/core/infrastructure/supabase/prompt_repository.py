"""
Supabase implementation of IPromptRepository.
"""

from supabase import Client

from ...domain.interfaces.prompt_repository import IPromptRepository


class SupabasePromptRepository(IPromptRepository):
    """Supabase-based prompt repository."""

    TABLE = "archon_prompts"

    def __init__(self, client: Client | None = None):
        """Initialize with optional Supabase client."""
        self._client = client
        self._initialized = False

    def _ensure_client(self) -> Client:
        """Get or create Supabase client."""
        if self._client is None:
            from src.server.utils import get_supabase_client
            self._client = get_supabase_client()
        return self._client

    async def get_all_prompts(self) -> dict[str, str]:
        """Get all prompts as a dictionary."""
        client = self._ensure_client()

        response = client.table(self.TABLE).select("*").execute()

        if response.data:
            return {
                prompt["prompt_name"]: prompt["prompt"]
                for prompt in response.data
            }
        return {}

    async def health_check(self) -> bool:
        """Check if repository is healthy."""
        try:
            client = self._ensure_client()
            client.table(self.TABLE).select("prompt_name").limit(1).execute()
            return True
        except Exception:
            return False
