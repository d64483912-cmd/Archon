# Database Abstraction Migration Manifest

## Overview

**Project**: Archon Database Provider Abstraction
**Goal**: Enable multiple database backends (Supabase, PostgreSQL, InMemory) via Repository Pattern
**Technique**: Branch by Abstraction (Martin Fowler)
**Validation Method**: Dependency Structure Matrix + Data Reconciliation

**Last Updated**: 2025-12-30
**Status Legend**:
- `[x]` Complete and validated
- `[~]` Partial (some implementations missing)
- `[ ]` Not started
- `[!]` Blocked or needs attention

---

## 1. Database Tables Inventory

| # | Table Name | Purpose | Status |
|---|------------|---------|--------|
| 1 | `archon_crawled_pages` | Document chunks with embeddings | [x] Abstracted |
| 2 | `archon_page_metadata` | Full page content and metadata | [x] Abstracted |
| 3 | `archon_sources` | Knowledge sources (crawled websites, uploads) | [x] Abstracted |
| 4 | `archon_code_examples` | Extracted code snippets with metadata | [x] Abstracted |
| 5 | `archon_projects` | Project management | [~] Postgres only |
| 6 | `archon_project_sources` | Link table between projects and sources | [x] Abstracted |
| 7 | `archon_tasks` | Task tracking linked to projects | [~] Postgres only |
| 8 | `archon_settings` | Application settings and credentials | [x] Abstracted |
| 9 | `archon_document_versions` | Document version history | [x] Abstracted |
| 10 | `archon_agent_work_orders` | Agent workflow execution state | [ ] Not abstracted |
| 11 | `archon_agent_work_order_steps` | Step history for workflows | [ ] Not abstracted |
| 12 | `archon_migrations` | Database migration tracking | [ ] Not abstracted |
| 13 | `archon_prompts` | LLM prompts | [ ] Not abstracted |
| 14 | `archon_configured_repositories` | Repository config for agent work orders | [ ] Not abstracted |

**Coverage**: 9/14 tables (64%)

---

## 2. Repository Pattern Implementation Matrix

### 2.1 Domain Interfaces (Contracts)

| # | Interface | File | Status | Validation |
|---|-----------|------|--------|------------|
| 1 | `IPageRepository` | `domain/interfaces/page_repository.py` | [x] Complete | Unit tests pass |
| 2 | `ISourceRepository` | `domain/interfaces/source_repository.py` | [x] Complete | Unit tests pass |
| 3 | `ICodeExampleRepository` | `domain/interfaces/code_example_repository.py` | [x] Complete | Unit tests pass |
| 4 | `IProjectRepository` | `domain/interfaces/project_repository.py` | [x] Complete | Unit tests pass |
| 5 | `IProjectSourceRepository` | `domain/interfaces/project_source_repository.py` | [x] Complete | Unit tests pass |
| 6 | `ITaskRepository` | `domain/interfaces/task_repository.py` | [x] Complete | Unit tests pass |
| 7 | `IVersionRepository` | `domain/interfaces/version_repository.py` | [x] Complete | Unit tests pass |
| 8 | `ISettingsRepository` | `domain/interfaces/settings_repository.py` | [x] Complete | Unit tests pass |
| 9 | `IEmbeddingService` | `domain/interfaces/embedding_service.py` | [x] Complete | Unit tests pass |

**Interface Coverage**: 9/9 (100%)

### 2.2 Supabase Implementations

| # | Repository | File | Status | Tests |
|---|------------|------|--------|-------|
| 1 | `SupabasePageRepository` | `infrastructure/supabase/page_repository.py` | [x] Complete | [x] |
| 2 | `SupabaseSourceRepository` | `infrastructure/supabase/source_repository.py` | [x] Complete | [x] |
| 3 | `SupabaseCodeExampleRepository` | `infrastructure/supabase/code_example_repository.py` | [x] Complete | [x] |
| 4 | `SupabaseProjectRepository` | `infrastructure/supabase/project_repository.py` | [ ] **MISSING** | [ ] |
| 5 | `SupabaseProjectSourceRepository` | `infrastructure/supabase/project_source_repository.py` | [x] Complete | [ ] |
| 6 | `SupabaseTaskRepository` | `infrastructure/supabase/task_repository.py` | [ ] **MISSING** | [ ] |
| 7 | `SupabaseVersionRepository` | `infrastructure/supabase/version_repository.py` | [x] Complete | [ ] |
| 8 | `SupabaseSettingsRepository` | `infrastructure/supabase/settings_repository.py` | [x] Complete | [x] |

**Supabase Coverage**: 6/8 (75%) - **2 MISSING**

### 2.3 PostgreSQL Implementations

| # | Repository | File | Status | Tests |
|---|------------|------|--------|-------|
| 1 | `PostgresPageRepository` | `infrastructure/postgres/page_repository.py` | [x] Complete | [x] Integration |
| 2 | `PostgresSourceRepository` | `infrastructure/postgres/source_repository.py` | [x] Complete | [x] Integration |
| 3 | `PostgresCodeExampleRepository` | `infrastructure/postgres/code_example_repository.py` | [x] Complete | [x] Integration |
| 4 | `PostgresProjectRepository` | `infrastructure/postgres/project_repository.py` | [x] Complete | [x] Integration |
| 5 | `PostgresProjectSourceRepository` | `infrastructure/postgres/project_source_repository.py` | [x] Complete | [x] Integration |
| 6 | `PostgresTaskRepository` | `infrastructure/postgres/task_repository.py` | [x] Complete | [x] Integration |
| 7 | `PostgresVersionRepository` | `infrastructure/postgres/version_repository.py` | [x] Complete | [x] Integration |
| 8 | `PostgresSettingsRepository` | `infrastructure/postgres/settings_repository.py` | [x] Complete | [x] Integration |

**PostgreSQL Coverage**: 8/8 (100%)

### 2.4 InMemory Implementations (Testing)

| # | Repository | File | Status | Notes |
|---|------------|------|--------|-------|
| 1 | `InMemoryPageRepository` | `infrastructure/memory/page_repository.py` | [x] Complete | For testing |
| 2 | `InMemorySourceRepository` | `infrastructure/memory/source_repository.py` | [ ] **MISSING** | Needed for tests |
| 3 | `InMemoryCodeExampleRepository` | `infrastructure/memory/code_example_repository.py` | [ ] **MISSING** | Needed for tests |
| 4 | `InMemoryProjectRepository` | `infrastructure/memory/project_repository.py` | [ ] **MISSING** | Needed for tests |
| 5 | `InMemoryProjectSourceRepository` | `infrastructure/memory/project_source_repository.py` | [ ] **MISSING** | Needed for tests |
| 6 | `InMemoryTaskRepository` | `infrastructure/memory/task_repository.py` | [ ] **MISSING** | Needed for tests |
| 7 | `InMemoryVersionRepository` | `infrastructure/memory/version_repository.py` | [ ] **MISSING** | Needed for tests |
| 8 | `InMemorySettingsRepository` | `infrastructure/memory/settings_repository.py` | [ ] **MISSING** | Needed for tests |
| 9 | `MockEmbeddingService` | `infrastructure/memory/embedding_service.py` | [x] Complete | For testing |

**InMemory Coverage**: 2/9 (22%) - **7 MISSING**

---

## 3. Dependency Injection Container

**File**: `python/src/core/container.py`

| # | Getter Function | Status | Supabase | Postgres | Memory |
|---|-----------------|--------|----------|----------|--------|
| 1 | `get_page_repository()` | [x] Complete | [x] | [x] | [x] |
| 2 | `get_source_repository()` | [x] Complete | [x] | [x] | [ ] |
| 3 | `get_code_example_repository()` | [x] Complete | [x] | [x] | [ ] |
| 4 | `get_project_repository()` | [~] Partial | [ ] | [x] | [ ] |
| 5 | `get_project_source_repository()` | [x] Complete | [x] | [x] | [ ] |
| 6 | `get_task_repository()` | [~] Partial | [ ] | [x] | [ ] |
| 7 | `get_version_repository()` | [x] Complete | [x] | [x] | [ ] |
| 8 | `get_settings_repository()` | [x] Complete | [x] | [x] | [ ] |
| 9 | `get_embedding_service()` | [x] Complete | [x] | [x] | [x] |

---

## 4. Service Layer Migration Status

### 4.1 Services Using Repository Pattern (COMPLETED)

| # | Service | File | Repository Used | Status |
|---|---------|------|-----------------|--------|
| 1 | `KnowledgeItemService` | `services/knowledge/knowledge_item_service.py` | ISourceRepository, IPageRepository, ICodeExampleRepository | [x] Abstracted |
| 2 | `CredentialService` | `services/credential_service.py` | ISettingsRepository | [x] Abstracted |
| 3 | `SourceManagementService` | `services/source_management_service.py` | ISourceRepository | [x] Abstracted |

### 4.2 Services with Direct Supabase Calls (NEED MIGRATION)

| # | Service | File | Tables Accessed | Priority | Status |
|---|---------|------|-----------------|----------|--------|
| 1 | `DocumentService` | `services/projects/document_service.py` | archon_projects | HIGH | [ ] Needs IDocumentRepository |
| 2 | `SourceLinkingService` | `services/projects/source_linking_service.py` | archon_project_sources | HIGH | [ ] Should use IProjectSourceRepository |
| 3 | `ProjectCreationService` | `services/projects/project_creation_service.py` | archon_projects | HIGH | [ ] Should use IProjectRepository |
| 4 | `ProjectService` | `services/projects/project_service.py` | archon_project_sources, archon_sources, archon_tasks | HIGH | [~] Mixed - has fallback Supabase |
| 5 | `TaskService` | `services/projects/task_service.py` | archon_tasks | HIGH | [~] Mixed |
| 6 | `VersioningService` | `services/projects/versioning_service.py` | archon_document_versions | MEDIUM | [ ] Should use IVersionRepository |
| 7 | `DocumentStorageService` | `services/storage/document_storage_service.py` | archon_crawled_pages | HIGH | [ ] Needs abstraction |
| 8 | `CodeStorageService` | `services/storage/code_storage_service.py` | archon_code_examples | HIGH | [ ] Should use ICodeExampleRepository |
| 9 | `PageStorageOperations` | `services/crawling/page_storage_operations.py` | archon_page_metadata | HIGH | [ ] Should use IPageRepository |
| 10 | `DocumentStorageOperations` | `services/crawling/document_storage_operations.py` | archon_sources, archon_crawled_pages | HIGH | [ ] Should use repositories |
| 11 | `RAGService` | `services/search/rag_service.py` | archon_page_metadata | MEDIUM | [ ] Read-only, lower priority |
| 12 | `DatabaseMetricsService` | `services/knowledge/database_metrics_service.py` | archon_sources, archon_crawled_pages, archon_code_examples | LOW | [ ] Metrics only |
| 13 | `MigrationService` | `services/migration_service.py` | archon_migrations | LOW | [ ] Schema management |
| 14 | `PromptService` | `services/prompt_service.py` | archon_prompts | LOW | [ ] Minimal usage |

### 4.3 Agents with Direct Supabase Calls

| # | Agent | File | Tables Accessed | Priority | Status |
|---|-------|------|-----------------|----------|--------|
| 1 | `DocumentAgent` | `agents/document_agent.py` | archon_projects | MEDIUM | [ ] Lines 152, 183 |

### 4.4 Agent Work Orders (Separate Subsystem)

| # | Module | File | Tables Accessed | Priority | Status |
|---|--------|------|-----------------|----------|--------|
| 1 | `SupabaseWorkOrderRepository` | `agent_work_orders/state_manager/supabase_repository.py` | archon_agent_work_orders, archon_agent_work_order_steps | LOW | [ ] Custom pattern |
| 2 | `AgentWorkOrdersClient` | `agent_work_orders/database/client.py` | archon_agent_work_orders, archon_agent_work_order_steps, archon_configured_repositories | LOW | [ ] Custom pattern |

---

## 5. API Routes Analysis

| # | Route | File | Database Access Method | Status |
|---|-------|------|------------------------|--------|
| 1 | `SettingsAPI` | `api_routes/settings_api.py` | Direct Supabase (counts only) | [ ] Should use repositories |
| 2 | `PagesAPI` | `api_routes/pages_api.py` | Direct Supabase | [ ] Should use IPageRepository |
| 3 | `ProjectsAPI` | `api_routes/projects_api.py` | Via services | [~] Depends on service status |
| 4 | `KnowledgeAPI` | `api_routes/knowledge_api.py` | Via services | [~] Depends on service status |
| 5 | `OllamaAPI` | `api_routes/ollama_api.py` | Via services | [x] No direct DB |

---

## 6. Validation Checklist

### 6.1 Per-Repository Validation Criteria

For each repository implementation, verify:

- [ ] All interface methods implemented
- [ ] Type hints match interface
- [ ] Error handling consistent
- [ ] Null/empty cases handled
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Data reconciliation: source vs target identical

### 6.2 Migration Completeness Criteria

- [ ] All interfaces defined (9/9)
- [ ] All Supabase implementations (6/8 - **2 MISSING**)
- [ ] All PostgreSQL implementations (8/8)
- [ ] All InMemory implementations (2/9 - **7 MISSING**)
- [ ] Container bindings complete
- [ ] All services use repositories (3/14+ - **MANY MISSING**)
- [ ] All API routes use services (partial)
- [ ] All agents use services (0/1)

---

## 7. Dependency Structure Matrix

```
                    Page  Source  CodeEx  Project  ProjSrc  Task  Version  Settings
Service Layer        |      |       |        |        |       |      |        |
---------------------|------|-------|--------|--------|-------|------|--------|--------
KnowledgeItemService | [x]  | [x]   | [x]    |        |       |      |        |
CredentialService    |      |       |        |        |       |      |        | [x]
SourceMgmtService    |      | [x]   |        |        |       |      |        |
DocumentService      |      |       |        | [ ]    |       |      |        |
SourceLinkingService |      |       |        |        | [ ]   |      |        |
ProjectCreationSvc   |      |       |        | [ ]    |       |      |        |
ProjectService       |      | [~]   |        | [~]    | [~]   | [~]  |        |
TaskService          |      |       |        |        |       | [~]  |        |
VersioningService    |      |       |        |        |       |      | [ ]    |
DocumentStorageSvc   | [ ]  |       |        |        |       |      |        |
CodeStorageService   |      |       | [ ]    |        |       |      |        |
PageStorageOps       | [ ]  |       |        |        |       |      |        |
DocumentStorageOps   | [ ]  | [ ]   |        |        |       |      |        |
RAGService           | [ ]  |       |        |        |       |      |        |
DatabaseMetricsSvc   |      | [ ]   | [ ]    |        |       |      |        |
```

Legend: `[x]` = Uses repository, `[ ]` = Direct Supabase, `[~]` = Mixed

---

## 8. Priority Action Items

### Phase 1: Complete Repository Layer (HIGH PRIORITY)

| # | Action | Effort | Status |
|---|--------|--------|--------|
| 1 | Implement `SupabaseProjectRepository` | 2h | [ ] TODO |
| 2 | Implement `SupabaseTaskRepository` | 2h | [ ] TODO |
| 3 | Update `container.py` for Supabase project/task | 30m | [ ] TODO |
| 4 | Update `__init__.py` exports for Supabase | 15m | [ ] TODO |

### Phase 2: Migrate Core Services (HIGH PRIORITY)

| # | Action | Effort | Status |
|---|--------|--------|--------|
| 5 | Refactor `ProjectService` to use repositories | 3h | [ ] TODO |
| 6 | Refactor `TaskService` to use repositories | 2h | [ ] TODO |
| 7 | Refactor `DocumentService` to use IProjectRepository | 2h | [ ] TODO |
| 8 | Refactor `SourceLinkingService` to use IProjectSourceRepository | 1h | [ ] TODO |
| 9 | Refactor `ProjectCreationService` to use IProjectRepository | 1h | [ ] TODO |
| 10 | Refactor `VersioningService` to use IVersionRepository | 1h | [ ] TODO |

### Phase 3: Migrate Storage Services (MEDIUM PRIORITY)

| # | Action | Effort | Status |
|---|--------|--------|--------|
| 11 | Refactor `DocumentStorageService` | 2h | [ ] TODO |
| 12 | Refactor `CodeStorageService` | 1h | [ ] TODO |
| 13 | Refactor `PageStorageOperations` | 2h | [ ] TODO |
| 14 | Refactor `DocumentStorageOperations` | 2h | [ ] TODO |

### Phase 4: InMemory Implementations (MEDIUM PRIORITY)

| # | Action | Effort | Status |
|---|--------|--------|--------|
| 15 | Implement `InMemorySourceRepository` | 1h | [ ] TODO |
| 16 | Implement `InMemoryCodeExampleRepository` | 1h | [ ] TODO |
| 17 | Implement `InMemoryProjectRepository` | 1h | [ ] TODO |
| 18 | Implement `InMemoryProjectSourceRepository` | 30m | [ ] TODO |
| 19 | Implement `InMemoryTaskRepository` | 1h | [ ] TODO |
| 20 | Implement `InMemoryVersionRepository` | 1h | [ ] TODO |
| 21 | Implement `InMemorySettingsRepository` | 30m | [ ] TODO |

### Phase 5: Lower Priority Items

| # | Action | Effort | Status |
|---|--------|--------|--------|
| 22 | Refactor `DocumentAgent` to use services | 1h | [ ] TODO |
| 23 | Refactor `RAGService` to use repositories | 1h | [ ] TODO |
| 24 | Refactor `DatabaseMetricsService` | 1h | [ ] TODO |
| 25 | Refactor API routes to remove direct Supabase | 2h | [ ] TODO |

### Phase 6: Agent Work Orders (OPTIONAL)

| # | Action | Effort | Status |
|---|--------|--------|--------|
| 26 | Create IWorkOrderRepository interface | 2h | [ ] TODO |
| 27 | Create PostgresWorkOrderRepository | 3h | [ ] TODO |
| 28 | Refactor AgentWorkOrdersClient | 2h | [ ] TODO |

---

## 9. Test Coverage Requirements

### Unit Tests Needed

| Repository | Supabase Tests | Postgres Tests | Memory Tests |
|------------|----------------|----------------|--------------|
| Page | [x] | [x] | [x] |
| Source | [x] | [x] | [ ] |
| CodeExample | [x] | [x] | [ ] |
| Project | [ ] | [x] | [ ] |
| ProjectSource | [ ] | [x] | [ ] |
| Task | [ ] | [x] | [ ] |
| Version | [ ] | [x] | [ ] |
| Settings | [x] | [x] | [ ] |

### Integration Tests Needed

- [ ] Full CRUD cycle per repository type
- [ ] Container switching between providers
- [ ] Service layer with each provider
- [ ] Data consistency across providers

---

## 10. Environment Configuration

### Required Environment Variables

```bash
# Provider Selection
REPOSITORY_TYPE=supabase|postgres|memory  # Default: supabase

# Supabase Configuration
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-key

# PostgreSQL Configuration (when REPOSITORY_TYPE=postgres)
POSTGRES_URL=postgresql://user:pass@host:port/db
# OR individual settings:
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=postgres
POSTGRES_USER=postgres
POSTGRES_PASSWORD=password
```

---

## 11. Summary Statistics

| Metric | Count | Percentage |
|--------|-------|------------|
| Tables abstracted | 9/14 | 64% |
| Interfaces defined | 9/9 | 100% |
| Supabase implementations | 6/8 | 75% |
| PostgreSQL implementations | 8/8 | 100% |
| InMemory implementations | 2/9 | 22% |
| Services using repositories | 3/14+ | ~21% |
| Total action items | 28 | - |
| Estimated total effort | ~40h | - |

---

## 12. Next Steps

1. **Immediate**: Complete SupabaseProjectRepository and SupabaseTaskRepository
2. **Short-term**: Migrate high-priority services to use repositories
3. **Medium-term**: Implement InMemory repositories for testing
4. **Long-term**: Complete all service migrations and remove direct Supabase calls

---

## Appendix A: File Locations

```
python/src/core/
├── domain/
│   ├── interfaces/           # Abstract repository contracts
│   │   ├── page_repository.py
│   │   ├── source_repository.py
│   │   ├── code_example_repository.py
│   │   ├── project_repository.py
│   │   ├── project_source_repository.py
│   │   ├── task_repository.py
│   │   ├── version_repository.py
│   │   ├── settings_repository.py
│   │   └── embedding_service.py
│   └── models/               # Domain models
├── infrastructure/
│   ├── supabase/            # Supabase implementations
│   ├── postgres/            # PostgreSQL implementations
│   └── memory/              # InMemory implementations
└── container.py             # Dependency injection
```

---

## Appendix B: Validation Commands

```bash
# Run all repository tests
uv run pytest tests/core/infrastructure/ -v

# Run specific provider tests
uv run pytest tests/core/infrastructure/postgres/ -v
uv run pytest tests/core/infrastructure/supabase/ -v

# Type checking
uv run mypy src/core/

# Linting
uv run ruff check src/core/
```

---

*This manifest follows the Branch by Abstraction technique (Martin Fowler) and uses Data Reconciliation validation (Telmai best practices) for migration completeness tracking.*
