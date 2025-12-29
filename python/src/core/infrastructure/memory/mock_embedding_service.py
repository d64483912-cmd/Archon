"""
MockEmbeddingService - Mock implementation for testing.

Generates deterministic embeddings based on text hash for testing
without requiring API calls.
"""

import hashlib

from ...domain.interfaces import IEmbeddingService


class MockEmbeddingService(IEmbeddingService):
    """
    Mock embedding service for unit testing.

    Generates deterministic embeddings based on text hash.
    Same text always produces same embedding.

    Usage:
        from src.core.infrastructure.memory import MockEmbeddingService
        from src.core import override_embedding_service, reset

        service = MockEmbeddingService(dimension=1536)
        override_embedding_service(service)
        # ... run tests ...
        reset()
    """

    def __init__(self, dimension: int = 1536):
        """
        Initialize mock service.

        Args:
            dimension: Embedding dimension to generate
        """
        self._dimension = dimension
        self._model_name = f"mock-embedding-{dimension}"

    async def get_embedding(self, text: str) -> list[float]:
        """
        Generate deterministic embedding from text hash.

        Uses SHA-256 hash to generate reproducible values.
        """
        return self._generate_embedding(text)

    async def get_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        return [self._generate_embedding(text) for text in texts]

    @property
    def dimension(self) -> int:
        """Get the embedding dimension."""
        return self._dimension

    @property
    def model_name(self) -> str:
        """Get the model name."""
        return self._model_name

    def _generate_embedding(self, text: str) -> list[float]:
        """
        Generate a deterministic embedding from text.

        Uses SHA-256 hash extended to fill the dimension.
        Values are normalized to [-1, 1] range.
        """
        # Create hash of text
        text_bytes = text.encode("utf-8")
        hash_bytes = hashlib.sha256(text_bytes).digest()

        # Extend hash to fill dimension
        embedding = []
        iteration = 0

        while len(embedding) < self._dimension:
            # Create varied hash for each segment
            segment_input = text_bytes + iteration.to_bytes(4, "little")
            segment_hash = hashlib.sha256(segment_input).digest()

            # Convert bytes to floats in [-1, 1]
            for byte in segment_hash:
                if len(embedding) >= self._dimension:
                    break
                # Map 0-255 to -1.0 to 1.0
                value = (byte / 127.5) - 1.0
                embedding.append(value)

            iteration += 1

        return embedding[: self._dimension]
