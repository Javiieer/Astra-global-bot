"""
Repositorio SQLite — FASE 1 MVP.

Registra sesión, acciones, resultados y rutas confirmadas.
- Separado por modo (SIMULATED/LIVE), versión 8.60 y revisión del fixture.
- Una acción enviada no cuenta como paso confirmado (solo confirmed=1).
- Reenviar el mismo resultado no duplica el paso (idempotencia por action_id).
- Una segunda sesión puede recuperar una ruta compatible como candidata
  y revalidarla.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from bot.astra_interface import ActionMode, ActionResult


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class BotRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row

    def close(self) -> None:
        self._conn.close()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def init_schema(self, schema_sql_path: str) -> None:
        with open(schema_sql_path, "r", encoding="utf-8") as f:
            schema = f.read()
        self._conn.executescript(schema)
        self._conn.commit()

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def create_session(
        self,
        session_id: str,
        mode: ActionMode,
        client_version: str,
        fixture_revision: int,
        goal_id: str,
        goal_version: int,
        max_steps: int,
        max_retries: int,
    ) -> None:
        self._conn.execute(
            """
            INSERT OR IGNORE INTO sessions
                (id, mode, client_version, fixture_revision, goal_id, goal_version,
                 status, started_at, max_steps, max_retries, steps_taken,
                 confirmed_actions, replans, path_taken)
            VALUES (?, ?, ?, ?, ?, ?, 'running', ?, ?, ?, 0, 0, 0, '[]')
            """,
            (
                session_id,
                mode.value,
                client_version,
                fixture_revision,
                goal_id,
                goal_version,
                _now_iso(),
                max_steps,
                max_retries,
            ),
        )
        self._conn.commit()

    def update_session_status(
        self,
        session_id: str,
        status: str,
        stop_reason: Optional[str] = None,
        steps_taken: Optional[int] = None,
        confirmed_actions: Optional[int] = None,
        replans: Optional[int] = None,
        path_taken: Optional[list[dict[str, int]]] = None,
        ended_at: Optional[str] = None,
    ) -> None:
        fields = ["status = ?"]
        values: list[Any] = [status]
        if stop_reason is not None:
            fields.append("stop_reason = ?")
            values.append(stop_reason)
        if steps_taken is not None:
            fields.append("steps_taken = ?")
            values.append(steps_taken)
        if confirmed_actions is not None:
            fields.append("confirmed_actions = ?")
            values.append(confirmed_actions)
        if replans is not None:
            fields.append("replans = ?")
            values.append(replans)
        if path_taken is not None:
            fields.append("path_taken = ?")
            values.append(json.dumps(path_taken))
        if ended_at is not None:
            fields.append("ended_at = ?")
            values.append(ended_at)
        values.append(session_id)
        self._conn.execute(
            f"UPDATE sessions SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        self._conn.commit()

    def get_session(self, session_id: str) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def insert_action(
        self,
        session_id: str,
        action_id: str,
        action_type: str,
        mode: ActionMode,
        target: Optional[tuple[int, int, int]] = None,
        npc_id: Optional[str] = None,
        retry_count: int = 0,
    ) -> None:
        self._conn.execute(
            """
            INSERT OR IGNORE INTO actions
                (id, session_id, action_type, target_x, target_y, target_z,
                 npc_id, mode, status, confirmed, retry_count, message,
                 position_before_x, position_before_y, position_before_z,
                 position_after_x, position_after_y, position_after_z,
                 timestamp_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', 0, 0, '', NULL, NULL, NULL,
                    NULL, NULL, NULL, 0)
            """,
            (
                action_id,
                session_id,
                action_type,
                target[0] if target else None,
                target[1] if target else None,
                target[2] if target else None,
                npc_id,
                mode.value,
            ),
        )
        self._conn.commit()

    def record_action_result(self, result: ActionResult) -> None:
        """Registra el resultado de una acción. Reenviar el mismo resultado no duplica el paso."""
        self._conn.execute(
            """
            UPDATE actions
            SET status = ?, confirmed = ?, retry_count = ?, message = ?,
                position_before_x = ?, position_before_y = ?, position_before_z = ?,
                position_after_x = ?, position_after_y = ?, position_after_z = ?,
                timestamp_ms = ?
            WHERE id = ?
            """,
            (
                result.status.value,
                1 if result.confirmed else 0,
                result.retry_count,
                result.message,
                result.position_before.x,
                result.position_before.y,
                result.position_before.z,
                result.position_after.x,
                result.position_after.y,
                result.position_after.z,
                result.timestamp_ms,
                result.action_id,
            ),
        )
        self._conn.execute(
            """
            INSERT OR IGNORE INTO results
                (id, session_id, action_id, status, confirmed, message)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                f"res_{result.action_id}",
                self._session_for_action(result.action_id),
                result.action_id,
                result.status.value,
                1 if result.confirmed else 0,
                result.message,
            ),
        )
        self._conn.commit()

    def _session_for_action(self, action_id: str) -> Optional[str]:
        row = self._conn.execute(
            "SELECT session_id FROM actions WHERE id = ?", (action_id,)
        ).fetchone()
        return row["session_id"] if row else None

    def get_confirmed_actions(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM actions WHERE session_id = ? AND confirmed = 1 ORDER BY created_at",
            (session_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Routes
    # ------------------------------------------------------------------

    def insert_route(
        self,
        route_id: str,
        session_id: str,
        mode: ActionMode,
        client_version: str,
        fixture_revision: int,
        start: tuple[int, int, int],
        target_npc_id: str,
        target_npc_pos: tuple[int, int, int],
        path: list[dict[str, int]],
    ) -> None:
        self._conn.execute(
            """
            INSERT OR IGNORE INTO routes
                (id, session_id, mode, client_version, fixture_revision,
                 start_x, start_y, start_z, target_npc_id, target_npc_x,
                 target_npc_y, target_npc_z, path_json, path_length, confirmed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                route_id,
                session_id,
                mode.value,
                client_version,
                fixture_revision,
                start[0],
                start[1],
                start[2],
                target_npc_id,
                target_npc_pos[0],
                target_npc_pos[1],
                target_npc_pos[2],
                json.dumps(path),
                len(path),
            ),
        )
        self._conn.commit()

    def find_candidate_route(
        self,
        mode: ActionMode,
        client_version: str,
        fixture_revision: int,
        target_npc_id: str,
        start: tuple[int, int, int],
    ) -> Optional[dict[str, Any]]:
        """Busca una ruta compatible como candidata para una segunda sesión."""
        row = self._conn.execute(
            """
            SELECT * FROM routes
            WHERE mode = ? AND client_version = ? AND fixture_revision = ?
              AND target_npc_id = ? AND start_x = ? AND start_y = ? AND start_z = ?
              AND confirmed = 1
            ORDER BY created_at DESC LIMIT 1
            """,
            (
                mode.value,
                client_version,
                fixture_revision,
                target_npc_id,
                start[0],
                start[1],
                start[2],
            ),
        ).fetchone()
        return dict(row) if row else None

    def confirm_route(self, route_id: str, validated_at: Optional[str] = None) -> None:
        self._conn.execute(
            "UPDATE routes SET confirmed = 1, validated_at = ? WHERE id = ?",
            (validated_at or _now_iso(), route_id),
        )
        self._conn.commit()

    def get_routes(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM routes WHERE session_id = ? ORDER BY created_at",
            (session_id,),
        ).fetchall()
        return [dict(r) for r in rows]
