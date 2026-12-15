CREATE TABLE art_styles (
    id INTEGER PRIMARY KEY,
    body TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE avatars (
    id INTEGER PRIMARY KEY,
    body TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE drawings (
    id INTEGER PRIMARY KEY,
    art_style_id INTEGER NOT NULL REFERENCES art_styles (id) ON DELETE CASCADE,
    avatar_id INTEGER REFERENCES avatars (id) ON DELETE CASCADE,
    avatar_body TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    svg TEXT,
    error TEXT,
    updated_at TEXT NOT NULL
);
CREATE INDEX drawings_status ON drawings (status, id);
CREATE TABLE series (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    premise TEXT NOT NULL,
    fiction INTEGER NOT NULL,
    style_id TEXT NOT NULL,
    art_style_id INTEGER REFERENCES art_styles (id) ON DELETE SET NULL,
    avatar_look_id INTEGER REFERENCES drawings (id) ON DELETE SET NULL,
    format TEXT NOT NULL,
    duration INTEGER NOT NULL,
    episode_count INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'planning',
    error TEXT,
    bible TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE episodes (
    id INTEGER PRIMARY KEY,
    series_id INTEGER NOT NULL REFERENCES series (id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    outline TEXT NOT NULL,
    planned_hook TEXT NOT NULL,
    summary TEXT,
    threads TEXT,
    hook TEXT,
    UNIQUE (series_id, number)
);
ALTER TABLE batches ADD COLUMN format TEXT NOT NULL DEFAULT 'standard';
ALTER TABLE batches ADD COLUMN art_style_id INTEGER REFERENCES art_styles (id) ON DELETE SET NULL;
ALTER TABLE batches ADD COLUMN avatar_look_id INTEGER REFERENCES drawings (id) ON DELETE SET NULL;
ALTER TABLE videos ADD COLUMN format TEXT NOT NULL DEFAULT 'standard';
ALTER TABLE videos ADD COLUMN art_style_id INTEGER REFERENCES art_styles (id) ON DELETE SET NULL;
ALTER TABLE videos ADD COLUMN avatar_look_id INTEGER REFERENCES drawings (id) ON DELETE SET NULL;
ALTER TABLE videos ADD COLUMN episode_id INTEGER REFERENCES episodes (id) ON DELETE SET NULL;
ALTER TABLE videos ADD COLUMN hold TEXT;
ALTER TABLE videos ADD COLUMN angle TEXT;
ALTER TABLE videos ADD COLUMN token_budget INTEGER;
ALTER TABLE videos ADD COLUMN script_accepted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE videos ADD COLUMN budget_cap_usd REAL;
ALTER TABLE videos ADD COLUMN chapters TEXT;
ALTER TABLE videos ADD COLUMN thumbnail INTEGER NOT NULL DEFAULT 1;
ALTER TABLE videos ADD COLUMN ai_use TEXT;
ALTER TABLE publications ADD COLUMN ai_label INTEGER;
CREATE TABLE sources (
    id INTEGER PRIMARY KEY,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    statement TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    published_at TEXT,
    added_by TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE INDEX sources_video ON sources (video_id);
CREATE TABLE claims (
    id INTEGER PRIMARY KEY,
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    source_id INTEGER REFERENCES sources (id) ON DELETE SET NULL,
    segment_id INTEGER,
    note TEXT NOT NULL
);
CREATE INDEX claims_video ON claims (video_id);
CREATE TABLE stages (
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    output TEXT,
    note TEXT,
    problem TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (video_id, name)
);
CREATE TABLE assets (
    video_id INTEGER NOT NULL REFERENCES videos (id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    source TEXT NOT NULL,
    license TEXT NOT NULL,
    rights TEXT NOT NULL,
    author TEXT NOT NULL,
    attribution TEXT NOT NULL,
    PRIMARY KEY (video_id, kind, key)
);
CREATE TABLE music_licenses (
    file TEXT PRIMARY KEY,
    license TEXT NOT NULL,
    source TEXT NOT NULL,
    rights TEXT NOT NULL,
    author TEXT NOT NULL,
    attribution TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE usage_log (
    id INTEGER PRIMARY KEY,
    video_id INTEGER REFERENCES videos (id) ON DELETE SET NULL,
    series_id INTEGER REFERENCES series (id) ON DELETE SET NULL,
    provider TEXT NOT NULL,
    purpose TEXT NOT NULL,
    model TEXT NOT NULL,
    tokens_in INTEGER NOT NULL,
    tokens_out INTEGER NOT NULL,
    tokens_cached INTEGER NOT NULL,
    status TEXT NOT NULL,
    cost_usd REAL NOT NULL,
    billed INTEGER NOT NULL,
    at TEXT NOT NULL
);
CREATE INDEX usage_video ON usage_log (video_id);
CREATE INDEX usage_at ON usage_log (at);
INSERT INTO usage_log (provider, purpose, model, tokens_in, tokens_out, tokens_cached, status, cost_usd, billed, at)
    SELECT 'claude', 'before cost tracking', '', input_tokens, output_tokens, 0, 'ok', 0, 0, at FROM claude_usage;
DROP TABLE claude_usage;
CREATE TABLE voices (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    owner TEXT NOT NULL,
    has_sample INTEGER NOT NULL DEFAULT 0,
    has_consent INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE voice_audit (
    id INTEGER PRIMARY KEY,
    voice_id INTEGER NOT NULL,
    voice_name TEXT NOT NULL,
    action TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE post_stats (
    publication_id INTEGER NOT NULL REFERENCES publications (id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    views INTEGER NOT NULL,
    likes INTEGER,
    comments INTEGER,
    PRIMARY KEY (publication_id, day)
);
CREATE TABLE channel_stats (
    platform TEXT PRIMARY KEY,
    body TEXT NOT NULL,
    error TEXT,
    at TEXT NOT NULL
);
INSERT INTO art_styles (body, updated_at) VALUES
    ('{"name":"Flat vector","technique":"Flat geometric shapes, no outlines, crisp edges","palette":["#10243e","#1f7a8c","#f2a541","#e85d4a","#f7f3e9"],"line_weight":"none","lighting":"Even light with one darker shade per shape","framing":"Wide, centred subject with generous space","background":"Simple layered shapes in two or three tones"}', '2026-12-15T00:00:00+00:00'),
    ('{"name":"Paper cutout","technique":"Layered cut paper with slightly uneven edges and soft drop shadows","palette":["#3b2f2f","#c8553d","#f28f3b","#588b8b","#ffe8d1"],"line_weight":"none","lighting":"Soft light from the upper left, shadows between layers","framing":"Stage-like, with foreground, middle and back layers","background":"Stacked paper hills or sheets"}', '2026-12-15T00:00:00+00:00'),
    ('{"name":"Chalkboard","technique":"Chalk strokes with rough, broken texture","palette":["#22332b","#f4f1e8","#f6d365","#8fd3c1","#f2a1a1"],"line_weight":"medium, uneven","lighting":"None, drawn lines only","framing":"Diagram-like, subject centred","background":"Dark board with faint chalk dust"}', '2026-12-15T00:00:00+00:00'),
    ('{"name":"Watercolor","technique":"Transparent washes with soft bleeding edges","palette":["#2e4057","#66a182","#edae49","#d1495b","#fbf6ea"],"line_weight":"thin, loose","lighting":"Soft daylight","framing":"Medium shot with fading borders","background":"Pale paper with loose washes"}', '2026-12-15T00:00:00+00:00'),
    ('{"name":"2D cel-shaded","technique":"Clean outlines with two-step hard shadows","palette":["#1b1b3a","#693668","#a74482","#f84aa7","#ffe3f1"],"line_weight":"medium, consistent","lighting":"Strong key light with hard shadow edges","framing":"Dynamic low or high angle","background":"Simplified setting with flat gradients"}', '2026-12-15T00:00:00+00:00'),
    ('{"name":"Retro 3D","technique":"Simple low-detail solids with faceted shading, like early computer graphics","palette":["#0d1b2a","#415a77","#ff7b00","#ffd166","#e0e1dd"],"line_weight":"none","lighting":"One hard light, visible facets","framing":"Three-quarter view from slightly above","background":"Plain horizon with a perspective grid"}', '2026-12-15T00:00:00+00:00');

-- Videos made before this version were never fact-checked, so the owner looks at them before they go live.
INSERT INTO events (video_id, level, message, at)
    SELECT id, 'warning', 'Taken off the schedule: this video was made before fact-checking. Look at it, then schedule it again.', updated_at
    FROM videos WHERE status = 'scheduled';
UPDATE videos SET status = 'ready' WHERE status = 'scheduled';
