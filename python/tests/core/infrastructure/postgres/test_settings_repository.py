"""
Tests for PostgresSettingsRepository.

Uses mocked asyncpg pool to test database operations without
requiring a real PostgreSQL instance.
"""

import os
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from src.core.domain.models import Setting
from src.core.infrastructure.postgres.settings_repository import (
    PostgresSettingsRepository,
    _get_connection_string,
)


class TestConnectionString:
    """Tests for connection string building."""

    def test_get_connection_string_from_url(self):
        """Test building connection string from POSTGRES_URL."""
        with patch.dict(os.environ, {"POSTGRES_URL": "postgresql://user:pass@host:5432/db"}):
            result = _get_connection_string()
            assert result == "postgresql://user:pass@host:5432/db"

    def test_get_connection_string_from_parts(self):
        """Test building connection string from individual variables."""
        with patch.dict(
            os.environ,
            {
                "POSTGRES_HOST": "myhost",
                "POSTGRES_PORT": "5433",
                "POSTGRES_DB": "mydb",
                "POSTGRES_USER": "myuser",
                "POSTGRES_PASSWORD": "mypass",
            },
            clear=True,
        ):
            os.environ.pop("POSTGRES_URL", None)
            result = _get_connection_string()
            assert result == "postgresql://myuser:mypass@myhost:5433/mydb"

    def test_missing_credentials_raises(self):
        """Test that missing credentials raises ValueError."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("POSTGRES_URL", None)
            os.environ.pop("POSTGRES_HOST", None)
            os.environ.pop("POSTGRES_USER", None)

            with pytest.raises(ValueError) as exc_info:
                _get_connection_string()

            assert "POSTGRES_URL" in str(exc_info.value) or "POSTGRES_HOST" in str(exc_info.value)


def create_mock_pool(mock_conn):
    """Create a properly mocked asyncpg pool with async context manager support."""
    mock_pool = AsyncMock()

    @asynccontextmanager
    async def mock_acquire():
        yield mock_conn

    mock_pool.acquire = mock_acquire
    return mock_pool


def sample_setting_row():
    """Create a sample setting row."""
    return {
        "id": "set-123",
        "key": "OPENAI_API_KEY",
        "value": "sk-test-12345",
        "encrypted_value": None,
        "is_encrypted": False,
        "category": "api_keys",
        "description": "OpenAI API key",
        "created_at": None,
        "updated_at": None,
    }


def sample_encrypted_setting_row():
    """Create a sample encrypted setting row."""
    return {
        "id": "set-456",
        "key": "DB_PASSWORD",
        "value": None,
        "encrypted_value": "encrypted-data-here",
        "is_encrypted": True,
        "category": "credentials",
        "description": "Database password",
        "created_at": None,
        "updated_at": None,
    }


class TestGetAllSettings:
    """Tests for get_all_settings."""

    @pytest.mark.asyncio
    async def test_get_all_settings_returns_list(self):
        """Test get_all_settings returns Setting objects."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[sample_setting_row()])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_all_settings()
        assert len(result) == 1
        assert result[0].key == "OPENAI_API_KEY"

    @pytest.mark.asyncio
    async def test_get_all_settings_empty(self):
        """Test get_all_settings returns empty list when no settings."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_all_settings()
        assert result == []


class TestGetSettingByKey:
    """Tests for get_setting_by_key."""

    @pytest.mark.asyncio
    async def test_get_setting_by_key_found(self):
        """Test get_setting_by_key returns Setting when found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=sample_setting_row())

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_setting_by_key("OPENAI_API_KEY")
        assert result is not None
        assert result.key == "OPENAI_API_KEY"
        assert result.value == "sk-test-12345"

    @pytest.mark.asyncio
    async def test_get_setting_by_key_not_found(self):
        """Test get_setting_by_key returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_setting_by_key("NONEXISTENT_KEY")
        assert result is None


class TestGetSettingsByCategory:
    """Tests for get_settings_by_category."""

    @pytest.mark.asyncio
    async def test_get_settings_by_category(self):
        """Test get_settings_by_category returns filtered settings."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[sample_setting_row()])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_settings_by_category("api_keys")
        assert len(result) == 1
        assert result[0].category == "api_keys"

    @pytest.mark.asyncio
    async def test_get_settings_by_category_empty(self):
        """Test get_settings_by_category returns empty list when no match."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_settings_by_category("nonexistent")
        assert result == []


class TestGetSettingsByKeys:
    """Tests for get_settings_by_keys."""

    @pytest.mark.asyncio
    async def test_get_settings_by_keys(self):
        """Test get_settings_by_keys returns matching settings."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[sample_setting_row()])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_settings_by_keys(["OPENAI_API_KEY", "OTHER_KEY"])
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_get_settings_by_keys_empty_list(self):
        """Test get_settings_by_keys returns empty list for empty input."""
        mock_conn = AsyncMock()
        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_settings_by_keys([])
        assert result == []


class TestUpsertSetting:
    """Tests for upsert_setting."""

    @pytest.mark.asyncio
    async def test_upsert_setting_returns_key(self):
        """Test upsert_setting returns the setting key."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"key": "NEW_SETTING"})

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        setting = Setting(
            key="NEW_SETTING",
            value="new-value",
            category="config",
        )

        result = await repo.upsert_setting(setting)
        assert result == "NEW_SETTING"


class TestUpdateSetting:
    """Tests for update_setting."""

    @pytest.mark.asyncio
    async def test_update_setting_success(self):
        """Test update_setting returns updated Setting."""
        mock_conn = AsyncMock()
        updated_row = {**sample_setting_row(), "value": "updated-value"}
        mock_conn.fetchrow = AsyncMock(return_value=updated_row)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.update_setting("OPENAI_API_KEY", {"value": "updated-value"})
        assert result is not None
        assert result.value == "updated-value"

    @pytest.mark.asyncio
    async def test_update_setting_not_found(self):
        """Test update_setting returns None when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.update_setting("NONEXISTENT", {"value": "new"})
        assert result is None


class TestDeleteSetting:
    """Tests for delete_setting."""

    @pytest.mark.asyncio
    async def test_delete_setting_returns_true(self):
        """Test delete_setting returns True when deleted."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value={"key": "DELETED_KEY"})

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.delete_setting("DELETED_KEY")
        assert result is True

    @pytest.mark.asyncio
    async def test_delete_setting_returns_false(self):
        """Test delete_setting returns False when not found."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=None)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.delete_setting("NONEXISTENT")
        assert result is False


class TestDeleteSettingsByCategory:
    """Tests for delete_settings_by_category."""

    @pytest.mark.asyncio
    async def test_delete_settings_by_category(self):
        """Test delete_settings_by_category returns deletion count."""
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock(return_value="DELETE 3")

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.delete_settings_by_category("api_keys")
        assert result == 3


class TestCountSettings:
    """Tests for count_settings."""

    @pytest.mark.asyncio
    async def test_count_all_settings(self):
        """Test count_settings returns total count."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=10)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.count_settings()
        assert result == 10

    @pytest.mark.asyncio
    async def test_count_settings_by_category(self):
        """Test count_settings with category filter."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=5)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.count_settings(category="api_keys")
        assert result == 5


class TestListCategories:
    """Tests for list_categories."""

    @pytest.mark.asyncio
    async def test_list_categories(self):
        """Test list_categories returns unique categories."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(
            return_value=[
                {"category": "api_keys"},
                {"category": "credentials"},
                {"category": "rag_strategy"},
            ]
        )

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.list_categories()
        assert len(result) == 3
        assert "api_keys" in result
        assert "credentials" in result
        assert "rag_strategy" in result

    @pytest.mark.asyncio
    async def test_list_categories_empty(self):
        """Test list_categories returns empty list when no categories."""
        mock_conn = AsyncMock()
        mock_conn.fetch = AsyncMock(return_value=[])

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.list_categories()
        assert result == []


class TestHealthCheck:
    """Tests for health_check."""

    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test health_check returns True when healthy."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(return_value=1)

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.health_check()
        assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self):
        """Test health_check returns False on error."""
        mock_conn = AsyncMock()
        mock_conn.fetchval = AsyncMock(side_effect=Exception("Connection failed"))

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.health_check()
        assert result is False


class TestEncryptedSettings:
    """Tests for encrypted setting handling."""

    @pytest.mark.asyncio
    async def test_get_encrypted_setting(self):
        """Test getting an encrypted setting."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=sample_encrypted_setting_row())

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_setting_by_key("DB_PASSWORD")
        assert result is not None
        assert result.is_encrypted is True
        assert result.encrypted_value == "encrypted-data-here"
        assert result.value is None

    @pytest.mark.asyncio
    async def test_get_display_value_masked(self):
        """Test that encrypted settings display as masked."""
        mock_conn = AsyncMock()
        mock_conn.fetchrow = AsyncMock(return_value=sample_encrypted_setting_row())

        mock_pool = create_mock_pool(mock_conn)
        repo = PostgresSettingsRepository(pool=mock_pool)

        result = await repo.get_setting_by_key("DB_PASSWORD")
        assert result.get_display_value() == "[ENCRYPTED]"
