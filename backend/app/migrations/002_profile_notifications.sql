CREATE TABLE profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    body TEXT NOT NULL
);
CREATE TABLE profile_photo (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    media_type TEXT NOT NULL,
    image BLOB NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE notification_preferences (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    body TEXT NOT NULL
);
CREATE TABLE notifications (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    video_id INTEGER REFERENCES videos (id) ON DELETE SET NULL,
    in_studio INTEGER NOT NULL,
    read INTEGER NOT NULL DEFAULT 0,
    telegram TEXT NOT NULL,
    telegram_error TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX notifications_telegram ON notifications (telegram, id);
CREATE INDEX notifications_video ON notifications (video_id);
ALTER TABLE sessions ADD COLUMN user_agent TEXT NOT NULL DEFAULT '';
ALTER TABLE sessions ADD COLUMN created_at TEXT;
ALTER TABLE sessions ADD COLUMN last_seen_at TEXT;
