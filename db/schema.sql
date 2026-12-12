-- Esquema SQLite — FASE 1 MVP astra-global-bot
-- Registra sesión, acciones, resultados y rutas confirmadas.
-- Separado por modo (SIMULATED/LIVE), versión 8.60 y revisión del fixture.
-- Una acción enviada no cuenta como paso confirmado.
-- Reenviar el mismo resultado no duplica el paso.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL CHECK (mode IN ('SIMULATED', 'LIVE')),
    client_version TEXT NOT NULL DEFAULT '8.60',
    fixture_revision INTEGER NOT NULL,
    goal_id TEXT NOT NULL,
    goal_version INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    stop_reason TEXT,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    max_steps INTEGER NOT NULL,
    max_retries INTEGER NOT NULL,
    steps_taken INTEGER NOT NULL DEFAULT 0,
    confirmed_actions INTEGER NOT NULL DEFAULT 0,
    replans INTEGER NOT NULL DEFAULT 0,
    path_taken TEXT  -- JSON array de posiciones confirmadas
);

CREATE TABLE IF NOT EXISTS actions (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    action_type TEXT NOT NULL CHECK (action_type IN ('observe', 'move', 'interact', 'stop')),
    target_x INTEGER,
    target_y INTEGER,
    target_z INTEGER,
    npc_id TEXT,
    mode TEXT NOT NULL CHECK (mode IN ('SIMULATED', 'LIVE')),
    status TEXT NOT NULL CHECK (status IN ('pending', 'sent', 'confirmed', 'failed', 'timeout', 'ambiguous')),
    confirmed INTEGER NOT NULL DEFAULT 0,
    retry_count INTEGER NOT NULL DEFAULT 0,
    message TEXT,
    position_before_x INTEGER,
    position_before_y INTEGER,
    position_before_z INTEGER,
    position_after_x INTEGER,
    position_after_y INTEGER,
    position_after_z INTEGER,
    timestamp_ms INTEGER DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE TABLE IF NOT EXISTS results (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    action_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('confirmed', 'failed', 'timeout', 'ambiguous')),
    confirmed INTEGER NOT NULL DEFAULT 0,
    message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (session_id) REFERENCES sessions(id),
    FOREIGN KEY (action_id) REFERENCES actions(id)
);

CREATE TABLE IF NOT EXISTS routes (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('SIMULATED', 'LIVE')),
    client_version TEXT NOT NULL DEFAULT '8.60',
    fixture_revision INTEGER NOT NULL,
    start_x INTEGER NOT NULL,
    start_y INTEGER NOT NULL,
    start_z INTEGER NOT NULL,
    target_npc_id TEXT NOT NULL,
    target_npc_x INTEGER NOT NULL,
    target_npc_y INTEGER NOT NULL,
    target_npc_z INTEGER NOT NULL,
    path_json TEXT NOT NULL,          -- JSON array de posiciones del camino
    path_length INTEGER NOT NULL,
    confirmed INTEGER NOT NULL DEFAULT 0,
    validated_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE INDEX IF NOT EXISTS idx_actions_session ON actions(session_id);
CREATE INDEX IF NOT EXISTS idx_actions_confirmed ON actions(session_id, confirmed);
CREATE INDEX IF NOT EXISTS idx_results_session ON results(session_id);
CREATE INDEX IF NOT EXISTS idx_routes_mode_version ON routes(mode, client_version, fixture_revision);
