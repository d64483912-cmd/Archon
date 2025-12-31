"""
Domain models - Pure data structures.

These models represent the core business entities without any
infrastructure concerns. They use Pydantic for validation.
"""

from .code_example import CodeExample, CodeExampleSearchResult
from .crawled_page import CrawledPage
from .document_version import DocumentVersion
from .page_metadata import PageMetadata
from .project import Project, ProjectStats
from .project_source import ProjectSource
from .search_result import SearchResult
from .setting import Setting
from .source import Source
from .task import Task, TaskCounts, TaskPriority, TaskStats, TaskStatus

__all__ = [
    "CodeExample",
    "CodeExampleSearchResult",
    "CrawledPage",
    "DocumentVersion",
    "PageMetadata",
    "Project",
    "ProjectSource",
    "ProjectStats",
    "SearchResult",
    "Setting",
    "Source",
    "Task",
    "TaskCounts",
    "TaskPriority",
    "TaskStats",
    "TaskStatus",
]
