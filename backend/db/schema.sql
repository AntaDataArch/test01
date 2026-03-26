PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member'
        CHECK (role IN ('member', 'admin')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS crawl_tasks (
    id TEXT PRIMARY KEY,
    owner_id TEXT,
    input_url TEXT NOT NULL,
    mode TEXT NOT NULL
        CHECK (
            mode IN (
                'list',
                'list_pagination',
                'list_detail',
                'table'
            )
        ),
    schema_json TEXT NOT NULL DEFAULT '{}',
    selector_spec_json TEXT NOT NULL DEFAULT '{}',
    runtime_config_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (
            status IN (
                'draft',
                'planned',
                'running',
                'paused',
                'archived'
            )
        ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS crawl_task_versions (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    schema_json TEXT NOT NULL,
    selector_spec_json TEXT NOT NULL,
    runtime_config_json TEXT NOT NULL,
    created_by TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES crawl_tasks (id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users (id),
    UNIQUE (task_id, version_number)
);

CREATE TABLE IF NOT EXISTS crawl_runs (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (
            status IN (
                'queued',
                'running',
                'success',
                'partial_success',
                'failed',
                'cancelled'
            )
        ),
    progress INTEGER NOT NULL DEFAULT 0 CHECK (progress >= 0 AND progress <= 100),
    stats_json TEXT NOT NULL DEFAULT '{}',
    error_message TEXT,
    started_at TEXT,
    finished_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES crawl_tasks (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS crawl_run_pages (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    page_index INTEGER NOT NULL,
    page_url TEXT NOT NULL,
    item_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ok'
        CHECK (status IN ('ok', 'warning', 'failed')),
    screenshot_path TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (run_id) REFERENCES crawl_runs (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS crawl_run_items (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    page_id TEXT,
    item_index INTEGER NOT NULL,
    data_json TEXT NOT NULL,
    data_hash TEXT NOT NULL,
    source_url TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (run_id) REFERENCES crawl_runs (id) ON DELETE CASCADE,
    FOREIGN KEY (page_id) REFERENCES crawl_run_pages (id) ON DELETE SET NULL,
    UNIQUE (run_id, data_hash)
);

CREATE TABLE IF NOT EXISTS crawl_templates (
    id TEXT PRIMARY KEY,
    owner_id TEXT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL
        CHECK (
            mode IN (
                'list',
                'list_pagination',
                'list_detail',
                'table'
            )
        ),
    schema_json TEXT NOT NULL,
    selector_spec_json TEXT NOT NULL,
    runtime_config_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users (id)
);

CREATE TABLE IF NOT EXISTS crawl_audit_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT,
    entity_type TEXT NOT NULL
        CHECK (
            entity_type IN (
                'task',
                'template',
                'run',
                'system'
            )
        ),
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE INDEX IF NOT EXISTS idx_crawl_tasks_owner_id
    ON crawl_tasks (owner_id);
CREATE INDEX IF NOT EXISTS idx_crawl_tasks_status
    ON crawl_tasks (status);
CREATE INDEX IF NOT EXISTS idx_crawl_runs_task_id
    ON crawl_runs (task_id);
CREATE INDEX IF NOT EXISTS idx_crawl_runs_status
    ON crawl_runs (status);
CREATE INDEX IF NOT EXISTS idx_crawl_run_pages_run_id
    ON crawl_run_pages (run_id);
CREATE INDEX IF NOT EXISTS idx_crawl_run_items_run_id
    ON crawl_run_items (run_id);
CREATE INDEX IF NOT EXISTS idx_crawl_templates_owner_id
    ON crawl_templates (owner_id);
CREATE INDEX IF NOT EXISTS idx_crawl_audit_logs_entity
    ON crawl_audit_logs (entity_type, entity_id);
