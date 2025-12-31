"""
Project model - Represents a project stored in archon_projects.

This model represents a project with its metadata, documents,
features, and linked sources.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Project(BaseModel):
    """
    A project entity with metadata and associated content.

    Attributes:
        id: Unique identifier (UUID from database)
        title: Project title
        description: Project description
        github_repo: Optional GitHub repository URL
        docs: List of document objects
        features: List of feature objects
        data: Additional data storage
        pinned: Whether the project is pinned
        technical_sources: Linked technical knowledge sources
        business_sources: Linked business knowledge sources
        created_at: Timestamp when record was created
        updated_at: Timestamp when record was last updated
    """

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: str | None = Field(default=None, description="UUID primary key")
    title: str = Field(..., description="Project title")
    description: str | None = Field(default=None, description="Project description")
    github_repo: str | None = Field(default=None, description="GitHub repository URL")
    docs: list[dict[str, Any]] = Field(default_factory=list, description="Project documents")
    features: list[dict[str, Any]] | dict[str, Any] = Field(
        default_factory=list, description="Project features"
    )
    data: list[dict[str, Any]] | dict[str, Any] = Field(
        default_factory=list, description="Additional data"
    )
    pinned: bool = Field(default=False, description="Whether project is pinned")
    technical_sources: list[dict[str, Any]] = Field(
        default_factory=list, description="Linked technical sources"
    )
    business_sources: list[dict[str, Any]] = Field(
        default_factory=list, description="Linked business sources"
    )
    created_at: datetime | None = Field(default=None, description="Creation timestamp")
    updated_at: datetime | None = Field(default=None, description="Last update timestamp")

    def to_insert_dict(self) -> dict[str, Any]:
        """
        Convert to dictionary for database insertion.

        Returns:
            Dictionary ready for database insertion
        """
        data: dict[str, Any] = {
            "title": self.title,
            "docs": self.docs,
            "features": self.features if isinstance(self.features, list) else [],
            "data": self.data if isinstance(self.data, list) else [],
        }

        if self.description:
            data["description"] = self.description

        if self.github_repo:
            data["github_repo"] = self.github_repo

        if self.pinned:
            data["pinned"] = self.pinned

        # Timestamps are typically set by the database or service layer
        now = datetime.now().isoformat()
        data["created_at"] = now
        data["updated_at"] = now

        return data

    def to_update_dict(self, fields: list[str] | None = None) -> dict[str, Any]:
        """
        Convert to dictionary for database update.

        Args:
            fields: Optional list of fields to include. If None, includes all set fields.

        Returns:
            Dictionary ready for database update
        """
        allowed_fields = [
            "title",
            "description",
            "github_repo",
            "docs",
            "features",
            "data",
            "pinned",
            "technical_sources",
            "business_sources",
        ]

        data: dict[str, Any] = {"updated_at": datetime.now().isoformat()}

        for field in allowed_fields:
            if fields is None or field in fields:
                value = getattr(self, field, None)
                if value is not None:
                    data[field] = value

        return data


class ProjectStats(BaseModel):
    """
    Statistics for a project (lightweight representation).

    Used when fetching project lists without full content.
    """

    model_config = ConfigDict(from_attributes=True)

    docs_count: int = Field(default=0, description="Number of documents")
    features_count: int = Field(default=0, description="Number of features")
    has_data: bool = Field(default=False, description="Whether project has data")
