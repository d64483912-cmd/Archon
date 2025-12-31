"""
Setting Domain Model

Represents application settings and credentials stored in archon_settings.
Supports both plain text and encrypted values.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class Setting(BaseModel):
    """
    Domain model for archon_settings table.

    Stores application configuration, API keys, and feature flags.
    Supports encryption for sensitive values.
    """

    id: str | None = None
    key: str
    value: str | None = None
    encrypted_value: str | None = None
    is_encrypted: bool = False
    category: str | None = None
    description: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_db_row(cls, row: dict[str, Any]) -> "Setting":
        """Create Setting from database row."""
        return cls(
            id=str(row.get("id")) if row.get("id") else None,
            key=row.get("key", ""),
            value=row.get("value"),
            encrypted_value=row.get("encrypted_value"),
            is_encrypted=row.get("is_encrypted", False),
            category=row.get("category"),
            description=row.get("description"),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_insert_dict(self) -> dict[str, Any]:
        """Convert to dictionary for database insert."""
        data = {
            "key": self.key,
            "is_encrypted": self.is_encrypted,
        }
        if self.is_encrypted:
            data["encrypted_value"] = self.encrypted_value
            data["value"] = None
        else:
            data["value"] = self.value
            data["encrypted_value"] = None

        if self.category:
            data["category"] = self.category
        if self.description:
            data["description"] = self.description

        return data

    def to_upsert_dict(self) -> dict[str, Any]:
        """Convert to dictionary for database upsert (includes key for conflict)."""
        return self.to_insert_dict()

    def get_display_value(self) -> str:
        """Get value for display (masked for encrypted)."""
        if self.is_encrypted:
            return "[ENCRYPTED]"
        return self.value or ""

    def has_value(self) -> bool:
        """Check if setting has a value (encrypted or plain)."""
        if self.is_encrypted:
            return bool(self.encrypted_value)
        return bool(self.value)
