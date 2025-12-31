"""
IPromptRepository interface - Abstract contract for prompt storage.

This interface defines operations for storing and retrieving AI prompts.
"""

from abc import ABC, abstractmethod


class IPromptRepository(ABC):
    """
    Abstract repository for prompt operations.

    Implementations:
        - SupabasePromptRepository: Uses Supabase client
        - PostgresPromptRepository: Uses asyncpg
        - InMemoryPromptRepository: For unit testing
    """

    @abstractmethod
    async def get_all_prompts(self) -> dict[str, str]:
        """
        Get all prompts as a dictionary.

        Returns:
            Dict mapping prompt_name to prompt text
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        Check if the repository is healthy.

        Returns:
            True if healthy, False otherwise
        """
        pass
