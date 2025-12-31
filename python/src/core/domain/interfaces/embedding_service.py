"""
IEmbeddingService interface - Abstract contract for embedding generation.

This interface defines operations for generating text embeddings.
Implementations can use OpenAI, local models, or mock services for testing.
"""

from abc import ABC, abstractmethod


class EmbeddingError(Exception):
    """Exception raised when embedding generation fails."""

    pass


class IEmbeddingService(ABC):
    """
    Abstract service for generating text embeddings.

    Implementations:
        - OpenAIEmbeddingService: Uses OpenAI API
        - OllamaEmbeddingService: Uses local Ollama models
        - MockEmbeddingService: For unit testing

    All methods are async to support various embedding providers.
    """

    @abstractmethod
    async def get_embedding(self, text: str) -> list[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector

        Raises:
            EmbeddingError: If embedding generation fails
        """
        pass

    @abstractmethod
    async def get_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for multiple texts.

        More efficient than calling get_embedding() in a loop.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors (same order as input)

        Raises:
            EmbeddingError: If embedding generation fails
        """
        pass

    @property
    @abstractmethod
    def dimension(self) -> int:
        """
        Get the embedding dimension.

        Returns:
            Dimension of embedding vectors (e.g., 768, 1536, 3072)
        """
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """
        Get the model name.

        Returns:
            Name of the embedding model (e.g., 'text-embedding-3-small')
        """
        pass
