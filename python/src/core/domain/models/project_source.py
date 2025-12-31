"""
ProjectSource domain model.

Represents a link between a project and a knowledge source,
with a type indicating technical or business classification.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class ProjectSource(BaseModel):
    """A link between a project and a knowledge source."""

    id: str | None = None
    project_id: str
    source_id: str
    notes: str | None = None  # "technical" or "business"
    created_at: datetime | None = None

    class Config:
        """Pydantic configuration."""

        from_attributes = True
