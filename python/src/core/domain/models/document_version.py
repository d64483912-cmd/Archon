"""
DocumentVersion Domain Model

Represents a version snapshot of project JSONB fields (docs, features, data, etc.)
for versioning and rollback capabilities.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class DocumentVersion(BaseModel):
    """
    Domain model for archon_document_versions table.

    Stores snapshots of project JSONB fields for version history and rollback.
    """

    id: str | None = None
    project_id: str
    field_name: str  # docs, features, data, prd, etc.
    version_number: int
    content: dict[str, Any] | list[dict[str, Any]] = Field(default_factory=dict)
    change_summary: str | None = None
    change_type: str = "update"  # update, backup, restore
    document_id: str | None = None  # Specific document ID if applicable
    created_by: str = "system"
    created_at: datetime | None = None

    @classmethod
    def from_db_row(cls, row: dict[str, Any]) -> "DocumentVersion":
        """Create DocumentVersion from database row."""
        return cls(
            id=str(row.get("id")) if row.get("id") else None,
            project_id=str(row.get("project_id")),
            field_name=row.get("field_name", ""),
            version_number=row.get("version_number", 1),
            content=row.get("content", {}),
            change_summary=row.get("change_summary"),
            change_type=row.get("change_type", "update"),
            document_id=row.get("document_id"),
            created_by=row.get("created_by", "system"),
            created_at=row.get("created_at"),
        )

    def to_insert_dict(self) -> dict[str, Any]:
        """Convert to dictionary for database insert."""
        data = {
            "project_id": self.project_id,
            "field_name": self.field_name,
            "version_number": self.version_number,
            "content": self.content,
            "change_summary": self.change_summary,
            "change_type": self.change_type,
            "created_by": self.created_by,
        }
        if self.document_id:
            data["document_id"] = self.document_id
        if self.created_at:
            data["created_at"] = self.created_at.isoformat()
        return data
