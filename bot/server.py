"""
Backend HTTP del bot — SIMULATED más canal LIVE QA acotado.

Servidor HTTP en loopback (127.0.0.1:8091) que expone el motor simulado al panel
y órdenes LIVE limitadas a Astra TestQA 8.60. Solo biblioteca estándar.

Endpoints:
  GET  /api/bot/state   → estado actual de la sesión
  POST /api/bot/start   → inicia una nueva sesión (body JSON: start_x, start_y, start_z)
  POST /api/bot/stop    → detiene la sesión actual

El botón del panel conserva modo SIMULATED. El canal LIVE requiere una instancia
explícita de LiveAdapter y el módulo local Astra QA; no conecta con TFS directamente.
"""

from __future__ import annotations

import json
import math
import os
import sys
import threading
import time
import uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import Any, Optional
from urllib.parse import parse_qs

# Asegurar que se puedan importar los paquetes locales (bot, storage)
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from bot.astra_interface import ActionMode, SimulatedAdapter
from bot.engine import BotEngine
from bot.quest_catalog import public_catalog
from bot import nvidia, dashboard


HOST = "127.0.0.1"

# Puerto del backend API del bot: fuente única = ports.json del repo
PORTS_PATH = os.path.join(REPO_ROOT, "ports.json")
with open(PORTS_PATH, "r", encoding="utf-8") as _f:
    _ports = json.load(_f)
PORT = int(_ports["services"]["bot_api"])

# Tiempo de caducidad de la telemetría LIVE (segundos sin pulso = desactualizada)
TELEMETRY_STALE_TTL_SECONDS = 10
QA_CHARACTER = "TestQA"
QA_CLIENT_VERSION = 860
QA_WORLD_HOSTS = {"127.0.0.1:7171", "127.0.0.1:7171:860"}


class BotBackend:
    """Orquestador del motor y el repositorio SQLite."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._engine: Optional[BotEngine] = None
        self._engine_thread: Optional[threading.Thread] = None
        self._session_id: Optional[str] = None
        self._stop_event = threading.Event()

        self.fixture = self._load_json(os.path.join(REPO_ROOT, "bot", "fixtures", "rookgaard_v1.json"))
        self.goal = self._load_json(os.path.join(REPO_ROOT, "bot", "goals", "go_to_npc_v1.json"))

        self.db_path = os.path.join(REPO_ROOT, "data", "bot_mvp.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

        # Telemetría LIVE del cliente (separada del modo SIMULADO del motor)
        self._telemetry: Optional[dict[str, Any]] = None
        self._telemetry_last_pulse: Optional[float] = None
        # Canal LIVE acotado: un único comando pendiente/en curso y recibos efímeros.
        self._live_command: Optional[dict[str, Any]] = None
        self._live_results: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _load_json(path: str) -> dict[str, Any]:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------

    def start(self, start_x: int = 0, start_y: int = 0, start_z: int = 0) -> dict[str, Any]:
        with self._lock:
            if self._engine is not None:
                snapshot = self._engine.get_state_snapshot()
                if snapshot.status == "running":
                    return {
                        "error": "already_running",
                        "session_id": self._session_id,
                        "status": snapshot.status,
                    }

            self._stop_event.clear()
            self._session_id = str(uuid.uuid4())

            adapter = SimulatedAdapter(self.fixture)
            adapter.set_start_position(start_x, start_y, start_z)

            self._engine = BotEngine(adapter, self.fixture, self.goal, self._session_id)

            # Registrar sesión en SQLite
            self._persist_session_start()

            # Arrancar el motor en hilo de fondo con paso visible
            self._engine_thread = threading.Thread(
                target=self._engine.run,
                kwargs={"step_delay": 0.4},
                daemon=True,
            )
            self._engine_thread.start()

            return {
                "session_id": self._session_id,
                "status": "running",
                "message": "Sesión iniciada (SIMULATED)",
            }

    def stop(self) -> dict[str, Any]:
        with self._lock:
            if self._engine is None:
                return {"error": "no_session", "status": "disconnected"}

            snapshot_before = self._engine.get_state_snapshot()
            if snapshot_before.status in ("stopped", "success", "blocked", "error"):
                return {
                    "status": snapshot_before.status,
                    "stop_reason": snapshot_before.stop_reason,
                    "message": "El motor ya estaba detenido.",
                }

            result = self._engine.stop()

            # Esperar a que el hilo del motor termine (confirma parada)
            if self._engine_thread and self._engine_thread.is_alive():
                self._engine_thread.join(timeout=5.0)

            snapshot_after = self._engine.get_state_snapshot()
            self._persist_session_end(snapshot_after)

            return {
                "status": snapshot_after.status,
                "stop_reason": snapshot_after.stop_reason,
                "message": "Parada confirmada por el motor (SIMULATED)",
                "action_result": result.to_dict(),
            }

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            if self._engine is None:
                return {
                    "status": "disconnected",
                    "session_id": None,
                    "message": "Backend sin sesión activa. Inicie desde el panel.",
                }
            snapshot = self._engine.get_state_snapshot()
            return {
                "session_id": snapshot.session_id,
                "mode": snapshot.mode.value,
                "status": snapshot.status,
                "stop_reason": snapshot.stop_reason,
                "current_position": (
                    snapshot.current_position.to_dict() if snapshot.current_position else None
                ),
                "steps_taken": snapshot.steps_taken,
                "confirmed_actions": snapshot.confirmed_actions,
                "replans": snapshot.replans,
                "path_taken": [p.to_dict() for p in snapshot.path_taken],
                "last_result": snapshot.last_result.to_dict() if snapshot.last_result else None,
            }

    # ------------------------------------------------------------------
    # Posición del cliente (telemetría LIVE, separada de SIMULADO)
    # ------------------------------------------------------------------

    def _validate_coordinates(self, body: dict[str, Any]) -> tuple[bool, Optional[str]]:
        """Valida que x, y, z estén presentes y sean enteros. No defaulta faltantes a 0."""
        for field in ("x", "y", "z"):
            if field not in body:
                return False, f"campo requerido ausente: {field}"
            if not isinstance(body[field], int) or isinstance(body[field], bool):
                return False, f"campo inválido: {field} debe ser entero"
        floor = body.get("floor", 0)
        if not isinstance(floor, int) or isinstance(floor, bool):
            return False, "campo inválido: floor debe ser entero"
        return True, None

    @staticmethod
    def _validate_qa_identity(body: dict[str, Any]) -> tuple[bool, Optional[str]]:
        """Solo admite el personaje y mundo aislados del laboratorio Astra 8.60."""
        if body.get("character") != QA_CHARACTER:
            return False, "sesión rechazada: character debe ser TestQA"
        if body.get("client_version") != QA_CLIENT_VERSION or isinstance(body.get("client_version"), bool):
            return False, "sesión rechazada: client_version debe ser 860"
        world_host = body.get("world_host")
        if not isinstance(world_host, str) or world_host not in QA_WORLD_HOSTS:
            return False, "sesión rechazada: world_host fuera del laboratorio loopback"
        return True, None

    @staticmethod
    def _validate_live_details(body: dict[str, Any]) -> tuple[bool, Optional[str], dict[str, Any]]:
        stats: dict[str, int | float] = {}
        integer_fields = ("health", "max_health", "mana", "max_mana", "soul", "level")
        for field in integer_fields:
            if field not in body:
                continue
            value = body[field]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                return False, f"campo inválido: {field}", {}
            stats[field] = value
        if "free_capacity" in body:
            value = body["free_capacity"]
            if (not isinstance(value, (int, float)) or isinstance(value, bool)
                    or not math.isfinite(value) or value < 0):
                return False, "campo inválido: free_capacity", {}
            stats["free_capacity"] = value

        creatures = body.get("creatures", [])
        if not isinstance(creatures, list) or len(creatures) > 64:
            return False, "campo inválido: creatures debe ser una lista de hasta 64", {}
        normalized: list[dict[str, Any]] = []
        for creature in creatures:
            if not isinstance(creature, dict) or not isinstance(creature.get("name"), str):
                return False, "criatura inválida", {}
            coords = (creature.get("x"), creature.get("y"), creature.get("z"))
            if any(not isinstance(v, int) or isinstance(v, bool) for v in coords):
                return False, "coordenadas de criatura inválidas", {}
            flags = (creature.get("is_npc"), creature.get("is_player"), creature.get("is_monster"))
            if any(not isinstance(v, bool) for v in flags):
                return False, "clasificación de criatura inválida", {}
            hp = creature.get("health_percent", 0)
            if not isinstance(hp, int) or isinstance(hp, bool) or not 0 <= hp <= 100:
                return False, "health_percent fuera de rango", {}
            normalized.append({
                "id": str(creature.get("id", ""))[:40],
                "name": creature["name"][:80],
                "x": coords[0], "y": coords[1], "z": coords[2],
                "is_npc": flags[0], "is_player": flags[1], "is_monster": flags[2],
                "health_percent": hp,
            })
        return True, None, {"player_stats": stats, "creatures": normalized}

    def record_position(
        self, x: int, y: int, z: int, floor: int = 0,
        character: str = QA_CHARACTER, client_version: int = QA_CLIENT_VERSION,
        world_host: str = "127.0.0.1:7171",
        details: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Registra una posición válida del cliente LIVE. Marca pulso reciente."""
        with self._lock:
            now = time.time()
            self._telemetry = {
                "x": x,
                "y": y,
                "z": z,
                "floor": floor,
                "character": character,
                "client_version": client_version,
                "world_host": world_host,
                "player_stats": (details or {}).get("player_stats", {}),
                "creatures": (details or {}).get("creatures", []),
                "stale": False,
                "updated_at": now,
            }
            self._telemetry_last_pulse = now
            return {"status": "ok", "position": self._telemetry}

    def get_position(self) -> dict[str, Any]:
        """Devuelve la última posición LIVE con su estado de caducidad."""
        with self._lock:
            pos = getattr(self, "_telemetry", None)
            if pos is None:
                return {
                    "status": "no_position",
                    "message": "Sin posición registrada del cliente",
                }

            # Calcular caducidad basada en pulso periódico
            is_stale = pos.get("stale", False)
            if self._telemetry_last_pulse is not None:
                elapsed = time.time() - self._telemetry_last_pulse
                if elapsed > TELEMETRY_STALE_TTL_SECONDS:
                    is_stale = True

            result = dict(pos)
            result["stale"] = is_stale
            result["status"] = "stale" if is_stale else "ok"
            return {"status": "ok", "position": result}

    def mark_position_stale(self) -> dict[str, Any]:
        """Marca la última posición como desactualizada (desconexión del cliente)."""
        with self._lock:
            pos = getattr(self, "_telemetry", None)
            if pos is None:
                return {"status": "no_position", "message": "Sin posición para marcar"}
            pos["stale"] = True
            result = dict(pos)
            result["status"] = "stale"
            return {"status": "ok", "position": result}

    def queue_live_move(self, action_id: str, target: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Encola un paso adyacente solo con telemetría fresca de TestQA."""
        with self._lock:
            if not isinstance(action_id, str) or not action_id or len(action_id) > 128:
                return 400, {"error": "invalid_action_id"}
            if action_id in self._live_results:
                return 409, {"error": "action_id_already_used"}
            if self._telemetry is None or self._telemetry_last_pulse is None:
                return 409, {"error": "no_live_telemetry"}
            if (self._telemetry.get("character") != QA_CHARACTER
                    or self._telemetry.get("client_version") != QA_CLIENT_VERSION
                    or self._telemetry.get("world_host") not in QA_WORLD_HOSTS):
                return 403, {"error": "invalid_live_qa_identity"}
            if time.time() - self._telemetry_last_pulse > TELEMETRY_STALE_TTL_SECONDS:
                return 409, {"error": "stale_live_telemetry"}
            if self._live_command is not None:
                return 409, {"error": "live_command_in_flight"}
            if not isinstance(target, dict):
                return 400, {"error": "invalid_target"}
            coords = (target.get("x"), target.get("y"), target.get("z"))
            if any(not isinstance(v, int) or isinstance(v, bool) for v in coords):
                return 400, {"error": "invalid_target_coordinates"}
            x, y, z = coords
            current = self._telemetry
            if z != current["z"] or max(abs(x - current["x"]), abs(y - current["y"])) != 1:
                return 409, {"error": "target_must_be_one_adjacent_tile_on_same_floor"}
            self._live_command = {
                "action_id": action_id,
                "type": "move",
                "origin": {key: current[key] for key in ("x", "y", "z")},
                "target": {"x": x, "y": y, "z": z},
                "claimed": False,
                "issued_at": time.time(),
            }
            return 202, {"status": "queued", "action_id": action_id}

    def claim_live_command(self) -> dict[str, Any]:
        """Entrega una sola vez el comando al cliente Astra QA conectado."""
        with self._lock:
            if self._live_command is None or self._live_command["claimed"]:
                return {"status": "idle"}
            if (self._telemetry is None or self._telemetry.get("character") != QA_CHARACTER
                    or self._telemetry.get("client_version") != QA_CLIENT_VERSION
                    or self._telemetry.get("world_host") not in QA_WORLD_HOSTS):
                return {"status": "idle", "reason": "invalid_live_qa_identity"}
            if self._telemetry_last_pulse is None or time.time() - self._telemetry_last_pulse > TELEMETRY_STALE_TTL_SECONDS:
                return {"status": "idle", "reason": "stale_live_telemetry"}
            self._live_command["claimed"] = True
            return {"status": "command", "command": dict(self._live_command)}

    def queue_live_stop(self, action_id: str) -> tuple[int, dict[str, Any]]:
        """Stop supersedes any queued step; Astra applies it at its next poll."""
        with self._lock:
            if not isinstance(action_id, str) or not action_id or len(action_id) > 128:
                return 400, {"error": "invalid_action_id"}
            if action_id in self._live_results:
                return 409, {"error": "action_id_already_used"}
            if self._telemetry is None or self._telemetry_last_pulse is None:
                return 409, {"error": "no_live_telemetry"}
            if (self._telemetry.get("character") != QA_CHARACTER
                    or self._telemetry.get("client_version") != QA_CLIENT_VERSION
                    or self._telemetry.get("world_host") not in QA_WORLD_HOSTS):
                return 403, {"error": "invalid_live_qa_identity"}
            if time.time() - self._telemetry_last_pulse > TELEMETRY_STALE_TTL_SECONDS:
                return 409, {"error": "stale_live_telemetry"}
            self._live_command = {
                "action_id": action_id,
                "type": "stop",
                "origin": {key: self._telemetry[key] for key in ("x", "y", "z")},
                "target": None,
                "claimed": False,
                "issued_at": time.time(),
            }
            return 202, {"status": "queued", "action_id": action_id}

    def get_live_result(self, action_id: str) -> dict[str, Any]:
        with self._lock:
            result = self._live_results.get(action_id)
            if result is not None:
                return dict(result)
            if self._live_command and self._live_command["action_id"] == action_id:
                return {"status": "pending", "action_id": action_id}
            return {"status": "unknown", "action_id": action_id}

    def record_live_result(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        with self._lock:
            command = self._live_command
            action_id = body.get("action_id")
            if command is None or not command["claimed"] or action_id != command["action_id"]:
                return 409, {"error": "no_matching_live_command"}
            observed = body.get("position")
            if not isinstance(observed, dict):
                return 400, {"error": "missing_observed_position"}
            coords = (observed.get("x"), observed.get("y"), observed.get("z"))
            if any(not isinstance(v, int) or isinstance(v, bool) for v in coords):
                return 400, {"error": "invalid_observed_position"}
            status = body.get("result")
            if status not in ("moved", "blocked", "rejected", "stopped", "not_confirmed"):
                return 400, {"error": "invalid_live_result"}
            target = command["target"]
            confirmed = (
                status == "moved" and target is not None
                and all(observed.get(k) == target[k] for k in ("x", "y", "z"))
            ) or (command["type"] == "stop" and status == "stopped")
            result = {
                "status": "confirmed" if confirmed else "failed" if status in ("blocked", "rejected", "stopped") else "ambiguous",
                "action_id": action_id,
                "result": status,
                "position": {"x": coords[0], "y": coords[1], "z": coords[2]},
                "confirmed": confirmed,
            }
            self._live_results[action_id] = result
            self._live_command = None
            # Acota memoria conservando únicamente los recibos recientes.
            if len(self._live_results) > 64:
                self._live_results.pop(next(iter(self._live_results)))
            return 200, dict(result)

    # ------------------------------------------------------------------
    # Persistencia (SQLite)
    # ------------------------------------------------------------------

    def _persist_session_start(self) -> None:
        if self._session_id is None:
            return
        from storage.repository import BotRepository

        repo = BotRepository(self.db_path)
        repo.init_schema(os.path.join(REPO_ROOT, "db", "schema.sql"))
        g = self.goal["goal"]
        f = self.fixture["fixture"]
        repo.create_session(
            session_id=self._session_id,
            mode=ActionMode.SIMULATED,
            client_version=f["client_version"],
            fixture_revision=f["revision"],
            goal_id=g["id"],
            goal_version=g["version"],
            max_steps=g["max_steps"],
            max_retries=g["max_retries_per_action"],
        )
        repo.close()

    def _persist_session_end(self, snapshot) -> None:
        if self._session_id is None:
            return
        from storage.repository import BotRepository

        repo = BotRepository(self.db_path)
        repo.update_session_status(
            session_id=self._session_id,
            status=snapshot.status,
            stop_reason=snapshot.stop_reason,
            steps_taken=snapshot.steps_taken,
            confirmed_actions=snapshot.confirmed_actions,
            replans=snapshot.replans,
            path_taken=[p.to_dict() for p in snapshot.path_taken],
        )
        repo.close()


# Instancia global del backend
backend = BotBackend()


class BotHandler(BaseHTTPRequestHandler):
    """Manejador de peticiones HTTP del backend."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Silenciar logs de acceso HTTP para mantener salida limpia
        return

    def _send_json(self, status_code: int, data: dict[str, Any]) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8")) if raw else {}

    # ----- GET -----

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/bot/nvidia":
            self._send_json(200, nvidia.status())
        elif self.path == "/api/bot/overview":
            self._send_json(200, dashboard.overview())
        elif self.path == "/api/bot/state":
            self._send_json(200, backend.get_state())
        elif self.path == "/api/bot/position":
            self._send_json(200, backend.get_position())
        elif self.path == "/api/bot/live/next":
            self._send_json(200, backend.claim_live_command())
        elif self.path.startswith("/api/bot/live/result?"):
            query = parse_qs(self.path.partition("?")[2])
            action_id = query.get("action_id", [""])[0]
            self._send_json(200, backend.get_live_result(action_id))
        elif self.path == "/api/bot/quests":
            try:
                catalog = public_catalog()
            except (OSError, ValueError, RecursionError):
                self._send_json(503, {"error": "quest_catalog_unavailable"})
            else:
                self._send_json(200, catalog)
        else:
            self._send_json(404, {"error": "not_found"})

    # ----- POST -----

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/bot/nvidia":
            if (self.client_address[0] != HOST or
                    self.headers.get("Origin") not in {"http://127.0.0.1:5173", "http://localhost:5173"} or
                    self.headers.get("X-Astra-Local") != "1" or
                    self.headers.get_content_type() != "application/json"):
                return self._send_json(403, {"error": "local"})
            try:
                if not 0 < int(self.headers.get("Content-Length", 0)) <= 8192:
                    raise ValueError
                body = self._read_body()
            except (ValueError, RecursionError):
                return self._send_json(400, {"error": "format"})
            return self._send_json(*nvidia.configure(body))
        if self.path == "/api/bot/quests":
            self._send_json(405, {"error": "read_only"})
            return
        body = self._read_body()
        if self.path == "/api/bot/start":
            start_x = int(body.get("start_x", 0))
            start_y = int(body.get("start_y", 0))
            start_z = int(body.get("start_z", 0))
            result = backend.start(start_x=start_x, start_y=start_y, start_z=start_z)
            code = 200 if "error" not in result else 409
            self._send_json(code, result)
        elif self.path == "/api/bot/stop":
            result = backend.stop()
            code = 200 if "error" not in result else 409
            self._send_json(code, result)
        elif self.path == "/api/bot/position":
            ok, err = backend._validate_coordinates(body)
            if not ok:
                self._send_json(400, {"error": err})
                return
            ok, err = backend._validate_qa_identity(body)
            if not ok:
                self._send_json(403, {"error": err})
                return
            ok, err, details = backend._validate_live_details(body)
            if not ok:
                self._send_json(400, {"error": err})
                return
            result = backend.record_position(
                x=body["x"], y=body["y"], z=body["z"], floor=body.get("floor", 0),
                character=body["character"], client_version=body["client_version"],
                world_host=body["world_host"], details=details,
            )
            self._send_json(200, result)
        elif self.path == "/api/bot/live/move":
            code, result = backend.queue_live_move(body.get("action_id"), body.get("target"))
            self._send_json(code, result)
        elif self.path == "/api/bot/live/stop":
            code, result = backend.queue_live_stop(body.get("action_id"))
            self._send_json(code, result)
        elif self.path == "/api/bot/live/result":
            code, result = backend.record_live_result(body)
            self._send_json(code, result)
        else:
            self._send_json(404, {"error": "not_found"})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), BotHandler)
    print(f"[astra-bot-backend] escuchando en http://{HOST}:{PORT} (loopback, SIMULATED + LIVE QA acotado)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
