CREATE TABLE owner (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    password_hash TEXT NOT NULL
);
CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
CREATE TABLE secrets (
    name TEXT PRIMARY KEY,
    ciphertext TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    body TEXT NOT NULL
);
CREATE TABLE batches (
    id INTEGER PRIMARY KEY,
    prompt TEXT,
    count INTEGER NOT NULL,
    style_id TEXT NOT NULL,
    duration INTEGER NOT NULL,
    mode TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    error TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX batches_status ON batches (status);
CREATE TABLE videos (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER REFERENCES batches (id) ON DELETE SET NULL,
    topic TEXT NOT NULL,
    style_id TEXT NOT NULL,
    duration INTEGER NOT NULL,
    mode TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    step TEXT,
    progress INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    title TEXT,
    script TEXT,
    has_files INTEGER NOT NULL DEFAULT 0,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX videos_status ON videos (status, id);
CREATE INDEX videos_batch ON videos (batch_id);
CREATE TABLE publications (
    id INTEGER PRIMARY KEY,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    target TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    remote_id TEXT,
    url TEXT,
    error TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (video_id, target)
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE INDEX events_video ON events (video_id, id);
CREATE TABLE schedule_slots (
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    time TEXT NOT NULL,
    PRIMARY KEY (weekday, time)
);
CREATE TABLE slot_runs (
    slot_key TEXT PRIMARY KEY,
    outcome TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE playlists (
    style_id TEXT PRIMARY KEY,
    playlist_id TEXT NOT NULL
);
CREATE TABLE claude_usage (
    id INTEGER PRIMARY KEY,
    model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE heartbeat (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    at TEXT NOT NULL
);
INSERT INTO schedule_slots (weekday, time) VALUES
    (0, '08:00'), (0, '18:00'), (1, '08:00'), (1, '18:00'), (2, '08:00'), (2, '18:00'),
    (3, '08:00'), (3, '18:00'), (4, '08:00'), (4, '18:00'), (5, '10:00'), (5, '19:00'),
    (6, '10:00'), (6, '19:00');
