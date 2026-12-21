BEGIN;
CREATE TABLE IF NOT EXISTS datasets (
    dataset_id TEXT PRIMARY KEY NOT NULL,
    source TEXT NOT NULL, captured_at TEXT NOT NULL,
    contract_version TEXT NOT NULL, labels_version TEXT NOT NULL,
    simulated INTEGER NOT NULL CHECK(simulated IN (0,1)),
    imported_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS groups (
    dataset_id TEXT NOT NULL REFERENCES datasets, group_id INTEGER NOT NULL,
    name TEXT NOT NULL, parent_id INTEGER,
    PRIMARY KEY(dataset_id,group_id),
    FOREIGN KEY(dataset_id,parent_id) REFERENCES groups DEFERRABLE INITIALLY DEFERRED
);
CREATE TABLE IF NOT EXISTS projects (
    dataset_id TEXT NOT NULL REFERENCES datasets, project_id INTEGER NOT NULL,
    name TEXT NOT NULL, group_id INTEGER,
    PRIMARY KEY(dataset_id,project_id),
    FOREIGN KEY(dataset_id,group_id) REFERENCES groups
);
CREATE TABLE IF NOT EXISTS users (
    dataset_id TEXT NOT NULL REFERENCES datasets, author_id INTEGER NOT NULL,
    PRIMARY KEY(dataset_id,author_id)
);
CREATE TABLE IF NOT EXISTS user_history (
    dataset_id TEXT NOT NULL, author_id INTEGER NOT NULL,
    type TEXT NOT NULL CHECK(type IN ('ai','human','unknown')),
    name TEXT NOT NULL, role TEXT NOT NULL,
    valid_from TEXT NOT NULL, valid_to TEXT, source TEXT NOT NULL,
    FOREIGN KEY(dataset_id,author_id) REFERENCES users
);
CREATE INDEX IF NOT EXISTS actor_period ON user_history(dataset_id,author_id,valid_from,valid_to);
CREATE TABLE IF NOT EXISTS merge_requests (
    dataset_id TEXT NOT NULL, project_id INTEGER NOT NULL, mr_id INTEGER NOT NULL,
    author_id INTEGER, merge_user_id INTEGER, state TEXT NOT NULL, target_branch TEXT NOT NULL,
    created_at TEXT, merged_at TEXT, web_url TEXT,
    files_complete INTEGER NOT NULL CHECK(files_complete IN (0,1)),
    PRIMARY KEY(dataset_id,project_id,mr_id),
    FOREIGN KEY(dataset_id,project_id) REFERENCES projects,
    FOREIGN KEY(dataset_id,author_id) REFERENCES users,
    FOREIGN KEY(dataset_id,merge_user_id) REFERENCES users
);
CREATE INDEX IF NOT EXISTS project_time ON merge_requests(dataset_id,project_id,merged_at);
CREATE INDEX IF NOT EXISTS mr_author ON merge_requests(dataset_id,author_id);
CREATE TABLE IF NOT EXISTS file_changes (
    dataset_id TEXT NOT NULL, project_id INTEGER NOT NULL, mr_id INTEGER NOT NULL,
    path TEXT NOT NULL, additions INTEGER, deletions INTEGER, complete INTEGER NOT NULL,
    PRIMARY KEY(dataset_id,project_id,mr_id,path),
    FOREIGN KEY(dataset_id,project_id,mr_id) REFERENCES merge_requests,
    CHECK((complete=1 AND typeof(additions)='integer' AND additions>=0
          AND typeof(deletions)='integer' AND deletions>=0)
       OR (complete=0 AND additions IS NULL AND deletions IS NULL))
);
CREATE TABLE IF NOT EXISTS releases (
    dataset_id TEXT NOT NULL, project_id INTEGER NOT NULL, tag TEXT NOT NULL,
    released_at TEXT, membership_known INTEGER NOT NULL CHECK(membership_known IN (0,1)),
    PRIMARY KEY(dataset_id,project_id,tag),
    FOREIGN KEY(dataset_id,project_id) REFERENCES projects
);
CREATE TABLE IF NOT EXISTS release_mr (
    dataset_id TEXT NOT NULL, project_id INTEGER NOT NULL, tag TEXT NOT NULL, mr_id INTEGER NOT NULL,
    PRIMARY KEY(dataset_id,project_id,tag,mr_id),
    FOREIGN KEY(dataset_id,project_id,tag) REFERENCES releases,
    FOREIGN KEY(dataset_id,project_id,mr_id) REFERENCES merge_requests
);
CREATE INDEX IF NOT EXISTS mr_tags ON release_mr(dataset_id,project_id,mr_id);
CREATE TABLE IF NOT EXISTS warnings (
    dataset_id TEXT NOT NULL REFERENCES datasets, code TEXT NOT NULL, message TEXT NOT NULL,
    project_id INTEGER, mr_id INTEGER, path TEXT
);
CREATE INDEX IF NOT EXISTS warning_scope ON warnings(dataset_id,project_id,mr_id);
COMMIT;
