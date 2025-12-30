"""
Tests for the dependency injection container.

Validates backend switching via REPOSITORY_TYPE environment variable.
"""

import os
from unittest.mock import patch

import pytest

from src.core import container


@pytest.fixture(autouse=True)
def reset_container():
    """Reset container state before each test."""
    container.reset()
    yield
    container.reset()


class TestContainerConfiguration:
    """Tests for container configuration."""

    def test_default_repository_type(self):
        """Test default repository type is supabase."""
        with patch.dict(os.environ, {}, clear=True):
            # Remove REPOSITORY_TYPE if present
            os.environ.pop("REPOSITORY_TYPE", None)

            repo_type = container.get_repository_type()

            assert repo_type == "supabase"

    def test_configure_memory_type(self):
        """Test configuring memory repository type."""
        with patch.dict(os.environ, {"REPOSITORY_TYPE": "memory"}):
            repo_type = container.get_repository_type()

            assert repo_type == "memory"

    def test_configure_postgres_type(self):
        """Test configuring postgres repository type."""
        with patch.dict(os.environ, {"REPOSITORY_TYPE": "postgres"}):
            repo_type = container.get_repository_type()

            assert repo_type == "postgres"

    def test_configure_via_function(self):
        """Test configuring via configure function."""
        container.configure(repository_type="memory")

        repo_type = container.get_repository_type()

        assert repo_type == "memory"

    def test_configure_overrides_env(self):
        """Test that configure() overrides environment variable."""
        with patch.dict(os.environ, {"REPOSITORY_TYPE": "postgres"}):
            container.configure(repository_type="memory")

            repo_type = container.get_repository_type()

            assert repo_type == "memory"


class TestGetPageRepository:
    """Tests for repository instantiation."""

    def test_get_memory_repository(self):
        """Test getting memory repository."""
        container.configure(repository_type="memory")

        repo = container.get_page_repository()

        from src.core.infrastructure.memory.page_repository import (
            InMemoryPageRepository,
        )

        assert isinstance(repo, InMemoryPageRepository)

    def test_get_repository_singleton(self):
        """Test that repository is singleton."""
        container.configure(repository_type="memory")

        repo1 = container.get_page_repository()
        repo2 = container.get_page_repository()

        assert repo1 is repo2

    def test_reset_clears_singleton(self):
        """Test that reset clears the singleton."""
        container.configure(repository_type="memory")

        repo1 = container.get_page_repository()
        container.reset()
        container.configure(repository_type="memory")
        repo2 = container.get_page_repository()

        assert repo1 is not repo2


class TestRepositoryOverride:
    """Tests for repository override (for testing)."""

    def test_override_repository(self):
        """Test overriding the repository."""
        from src.core.infrastructure.memory.page_repository import (
            InMemoryPageRepository,
        )

        custom_repo = InMemoryPageRepository()

        container.override_repository(custom_repo)

        repo = container.get_page_repository()

        assert repo is custom_repo

    def test_reset_clears_override(self):
        """Test that reset clears override."""
        from src.core.infrastructure.memory.page_repository import (
            InMemoryPageRepository,
        )

        custom_repo = InMemoryPageRepository()
        container.override_repository(custom_repo)

        container.reset()
        container.configure(repository_type="memory")

        repo = container.get_page_repository()

        assert repo is not custom_repo


class TestEmbeddingService:
    """Tests for embedding service instantiation."""

    def test_get_mock_embedding_service(self):
        """Test getting mock embedding service."""
        from src.core.infrastructure.memory.mock_embedding_service import (
            MockEmbeddingService,
        )

        service = container.get_embedding_service()

        assert isinstance(service, MockEmbeddingService)

    def test_embedding_service_singleton(self):
        """Test that embedding service is singleton."""
        service1 = container.get_embedding_service()
        service2 = container.get_embedding_service()

        assert service1 is service2

    def test_override_embedding_service(self):
        """Test overriding embedding service."""
        from src.core.infrastructure.memory.mock_embedding_service import (
            MockEmbeddingService,
        )

        custom_service = MockEmbeddingService(dimension=768)

        container.override_embedding_service(custom_service)

        service = container.get_embedding_service()

        assert service is custom_service
        assert service.dimension == 768


class TestInvalidConfiguration:
    """Tests for invalid configuration handling."""

    def test_invalid_repository_type(self):
        """Test that invalid repository type raises error."""
        container.configure(repository_type="invalid")

        with pytest.raises(ValueError) as exc_info:
            container.get_page_repository()

        assert "Unknown repository type" in str(exc_info.value)

    def test_postgres_missing_credentials(self):
        """Test that postgres repository raises ValueError without credentials."""
        # Reset first to clear any cached instances
        container.reset()

        # Mock env with postgres type but no credentials
        with patch.dict(
            os.environ,
            {"REPOSITORY_TYPE": "postgres"},
            clear=True,
        ):
            with pytest.raises(ValueError) as exc_info:
                container.get_page_repository()

            assert "POSTGRES_HOST" in str(exc_info.value) or "POSTGRES_URL" in str(exc_info.value)


class TestSupabaseRepositoryRequirements:
    """Tests for Supabase repository environment requirements."""

    def test_supabase_without_credentials_raises(self):
        """Test that Supabase without credentials raises error."""
        container.configure(repository_type="supabase")

        # Clear Supabase env vars
        with patch.dict(
            os.environ,
            {"SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""},
            clear=False,
        ):
            os.environ.pop("SUPABASE_URL", None)
            os.environ.pop("SUPABASE_SERVICE_KEY", None)

            with pytest.raises(ValueError) as exc_info:
                container.get_page_repository()

            assert "SUPABASE_URL" in str(exc_info.value)
