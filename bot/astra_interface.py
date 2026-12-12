"""
Astra interface — FASE 1 MVP.

Define el contrato entre el motor del bot y el adaptador de AstraClient.
Modos: SIMULATED (esta fase) y LIVE (bridge Lua de AstraClient, fase posterior).

No se inventan APIs ni confirmaciones del cliente real. El adaptador simulado
devuelve resultados determinísticos para pruebas reproducibles. El adaptador LIVE
se conectará al bridge Lua de AstraClient por ruta/local cuando exista; no se
promocionan datos de una fuente a la otra.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import json
import time
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class ActionMode(str, Enum):
    SIMULATED = "SIMULATED"
    LIVE = "LIVE"


class ActionType(str, Enum):
    OBSERVE = "observe"
    MOVE = "move"
    INTERACT = "interact"
    STOP = "stop"


class ActionStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    AMBIGUOUS = "ambiguous"


@dataclass
class Position:
    x: int
    y: int
    z: int

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Position):
            return NotImplemented
        return self.x == other.x and self.y == other.y and self.z == other.z

    def __hash__(self) -> int:
        return hash((self.x, self.y, self.z))

    def adjacent_to(self, other: "Position") -> bool:
        return (
            self.z == other.z
            and abs(self.x - other.x) <= 1
            and abs(self.y - other.y) <= 1
            and (self.x, self.y) != (other.x, other.y)
        )

    def to_dict(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y, "z": self.z}


@dataclass
class ActionResult:
    action_id: str
    action_type: ActionType
    status: ActionStatus
    position_before: Position
    position_after: Position
    mode: ActionMode
    message: str = ""
    confirmed: bool = False
    timestamp_ms: int = 0
    retry_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def is_success(self) -> bool:
        return self.status == ActionStatus.CONFIRMED and self.confirmed

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "action_type": self.action_type.value,
            "status": self.status.value,
            "position_before": self.position_before.to_dict(),
            "position_after": self.position_after.to_dict(),
            "mode": self.mode.value,
            "message": self.message,
            "confirmed": self.confirmed,
            "timestamp_ms": self.timestamp_ms,
            "retry_count": self.retry_count,
            "metadata": self.metadata,
        }


@dataclass
class Observation:
    position: Position
    visible_npcs: list[dict[str, Any]]
    walkable_tiles: list[Position]
    blocked_tiles: list[Position]
    mode: ActionMode
    timestamp_ms: int = 0
    player_stats: dict[str, int | float] = field(default_factory=dict)
    visible_creatures: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": self.position.to_dict(),
            "visible_npcs": self.visible_npcs,
            "walkable_tiles": [t.to_dict() for t in self.walkable_tiles],
            "blocked_tiles": [t.to_dict() for t in self.blocked_tiles],
            "mode": self.mode.value,
            "timestamp_ms": self.timestamp_ms,
            "player_stats": self.player_stats,
            "visible_creatures": self.visible_creatures,
        }


class AstraAdapter:
    """
    Interfaz de Astra. Los adaptadores concretos (simulado / LIVE) la implementan.
    """

    mode: ActionMode

    def observe(self) -> Observation:
        raise NotImplementedError

    def move(self, target: Position, action_id: str) -> ActionResult:
        raise NotImplementedError

    def interact(self, npc_id: str, action_id: str) -> ActionResult:
        raise NotImplementedError

    def stop(self) -> ActionResult:
        raise NotImplementedError

    def is_reachable(self) -> bool:
        raise NotImplementedError

    def close(self) -> None:
        pass


class SimulatedAdapter(AstraAdapter):
    """
    Adaptador simulado para la FASE 1. No conecta con AstraClient real.
    Devuelve resultados determinísticos basados en el fixture cargado.

    Modo: SIMULATED. Nunca se promociona a LIVE sin un bridge Lua validado.
    """

    def __init__(self, fixture: dict[str, Any]) -> None:
        self.mode = ActionMode.SIMULATED
        self._fixture = fixture
        self._position = Position(
            fixture["fixture"]["start_positions"][0]["x"],
            fixture["fixture"]["start_positions"][0]["y"],
            fixture["fixture"]["start_positions"][0]["z"],
        )
        self._blocked = {
            (t["x"], t["y"]): t for t in fixture["fixture"].get("blocked_tiles", [])
        }
        self._npcs = {
            n["id"]: n for n in fixture["fixture"].get("npcs", [])
        }
        self._size = fixture["fixture"]["size"]
        self._stopped = False
        self._action_counter = 0

    def set_start_position(self, x: int, y: int, z: int = 0) -> None:
        self._position = Position(x, y, z)
        self._stopped = False

    def observe(self) -> Observation:
        if self._stopped:
            return Observation(
                position=self._position,
                visible_npcs=[],
                walkable_tiles=[],
                blocked_tiles=[Position(x, y, self._position.z) for (x, y) in self._blocked],
                mode=self.mode,
                timestamp_ms=0,
            )
        walkable: list[Position] = []
        for y in range(self._size["height"]):
            for x in range(self._size["width"]):
                if (x, y) not in self._blocked:
                    walkable.append(Position(x, y, self._position.z))
        visible = [
            {
                "id": nid,
                "name": n["name"],
                "x": n["x"],
                "y": n["y"],
                "z": n["z"],
                "distance": abs(self._position.x - n["x"]) + abs(self._position.y - n["y"]),
            }
            for nid, n in self._npcs.items()
        ]
        return Observation(
            position=self._position,
            visible_npcs=visible,
            walkable_tiles=walkable,
            blocked_tiles=[Position(x, y, self._position.z) for (x, y) in self._blocked],
            mode=self.mode,
            timestamp_ms=0,
        )

    def move(self, target: Position, action_id: str) -> ActionResult:
        before = Position(self._position.x, self._position.y, self._position.z)
        self._action_counter += 1

        if self._stopped:
            return ActionResult(
                action_id=action_id,
                action_type=ActionType.MOVE,
                status=ActionStatus.FAILED,
                position_before=before,
                position_after=before,
                mode=self.mode,
                message="adapter stopped",
                confirmed=False,
                retry_count=0,
            )

        if (target.x, target.y) in self._blocked:
            return ActionResult(
                action_id=action_id,
                action_type=ActionType.MOVE,
                status=ActionStatus.FAILED,
                position_before=before,
                position_after=before,
                mode=self.mode,
                message=f"tile ({target.x},{target.y}) is blocked",
                confirmed=False,
                retry_count=0,
            )

        dx = target.x - self._position.x
        dy = target.y - self._position.y
        step_x = 1 if dx > 0 else -1 if dx < 0 else 0
        step_y = 1 if dy > 0 else -1 if dy < 0 else 0

        new_x = self._position.x + step_x
        new_y = self._position.y + step_y

        if (new_x, new_y) in self._blocked:
            # Bloqueo inesperado: no se avanza
            return ActionResult(
                action_id=action_id,
                action_type=ActionType.MOVE,
                status=ActionStatus.FAILED,
                position_before=before,
                position_after=before,
                mode=self.mode,
                message=f"unexpected block at ({new_x},{new_y})",
                confirmed=False,
                retry_count=0,
            )

        self._position = Position(new_x, new_y, self._position.z)
        after = Position(self._position.x, self._position.y, self._position.z)

        # El adaptador confirma el movimiento; el motor verifica si se llegó al NPC.
        return ActionResult(
            action_id=action_id,
            action_type=ActionType.MOVE,
            status=ActionStatus.CONFIRMED,
            position_before=before,
            position_after=after,
            mode=self.mode,
            message="moved one step",
            confirmed=True,
            retry_count=0,
        )

    def interact(self, npc_id: str, action_id: str) -> ActionResult:
        before = Position(self._position.x, self._position.y, self._position.z)
        self._action_counter += 1

        if self._stopped:
            return ActionResult(
                action_id=action_id,
                action_type=ActionType.INTERACT,
                status=ActionStatus.FAILED,
                position_before=before,
                position_after=before,
                mode=self.mode,
                message="adapter stopped",
                confirmed=False,
                retry_count=0,
            )

        npc = self._npcs.get(npc_id)
        if not npc:
            return ActionResult(
                action_id=action_id,
                action_type=ActionType.INTERACT,
                status=ActionStatus.FAILED,
                position_before=before,
                position_after=before,
                mode=self.mode,
                message=f"npc {npc_id} not found",
                confirmed=False,
                retry_count=0,
            )

        npc_pos = Position(npc["x"], npc["y"], npc["z"])
        radius = npc.get("interaction_radius", 1)

        if not self._position.adjacent_to(npc_pos) and self._position != npc_pos:
            return ActionResult(
                action_id=action_id,
                action_type=ActionType.INTERACT,
                status=ActionStatus.FAILED,
                position_before=before,
                position_after=before,
                mode=self.mode,
                message=f"too far from {npc_id} (radius {radius})",
                confirmed=False,
                retry_count=0,
            )

        return ActionResult(
            action_id=action_id,
            action_type=ActionType.INTERACT,
            status=ActionStatus.CONFIRMED,
            position_before=before,
            position_after=before,
            mode=self.mode,
            message=f"interaction confirmed with {npc_id}",
            confirmed=True,
            retry_count=0,
        )

    def stop(self) -> ActionResult:
        before = Position(self._position.x, self._position.y, self._position.z)
        self._stopped = True
        return ActionResult(
            action_id="stop",
            action_type=ActionType.STOP,
            status=ActionStatus.CONFIRMED,
            position_before=before,
            position_after=before,
            mode=self.mode,
            message="adapter stopped; no more actions will be emitted",
            confirmed=True,
        )

    def is_reachable(self) -> bool:
        return not self._stopped

    def close(self) -> None:
        self._stopped = True


class LiveAdapter(AstraAdapter):
    """Astra QA adapter: fresh TestQA telemetry, one-tile steps, receipts and stop.

    This intentionally does not implement NPC interaction, combat or healing.
    The installed Astra module must be enabled for commands to be consumed.
    """

    def __init__(
        self, base_url: str = "http://127.0.0.1:8091/api/bot",
        request_timeout: float = 2.0, action_timeout: float = 6.0,
        poll_interval: float = 0.1,
    ) -> None:
        self.mode = ActionMode.LIVE
        self.base_url = base_url.rstrip("/")
        self.request_timeout = request_timeout
        self.action_timeout = action_timeout
        self.poll_interval = poll_interval
        self._connected = False
        self._stopped = False
        self._last_position: Optional[Position] = None

    def _request(self, method: str, path: str, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        raw = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            self.base_url + path, data=raw, method=method,
            headers={"Content-Type": "application/json"} if raw is not None else {},
        )
        try:
            with urlopen(request, timeout=self.request_timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
                return result if isinstance(result, dict) else {"error": "invalid_json_response"}
        except HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                body = {}
            return {"error": body.get("error", f"http_{exc.code}"), "http_status": exc.code}
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            return {"error": f"transport_error: {exc}"}

    @staticmethod
    def _now_ms() -> int:
        return int(time.time() * 1000)

    def _failure(
        self, action_id: str, action_type: ActionType, before: Position,
        message: str, status: ActionStatus = ActionStatus.FAILED,
    ) -> ActionResult:
        return ActionResult(
            action_id=action_id, action_type=action_type, status=status,
            position_before=before, position_after=before, mode=self.mode,
            message=message, confirmed=False, timestamp_ms=self._now_ms(),
        )

    def observe(self) -> Observation:
        response = self._request("GET", "/position")
        sample = response.get("position") if response.get("status") == "ok" else None
        if (not isinstance(sample, dict) or sample.get("stale") is not False
                or sample.get("character") != "TestQA"
                or sample.get("client_version") != 860
                or sample.get("world_host") not in ("127.0.0.1:7171", "127.0.0.1:7171:860")):
            self._connected = False
            raise ConnectionError(response.get("error", "Astra QA sin telemetría fresca y válida"))
        try:
            position = Position(sample["x"], sample["y"], sample["z"])
        except (KeyError, TypeError):
            self._connected = False
            raise ConnectionError("Telemetría Astra inválida") from None
        if any(not isinstance(v, int) or isinstance(v, bool) for v in (position.x, position.y, position.z)):
            self._connected = False
            raise ConnectionError("Coordenadas Astra inválidas")
        self._connected = True
        self._last_position = position
        return Observation(
            position=position,
            visible_npcs=[c for c in sample.get("creatures", []) if c.get("is_npc") is True],
            walkable_tiles=[], blocked_tiles=[], mode=self.mode,
            timestamp_ms=int(sample.get("updated_at", time.time()) * 1000),
            player_stats=sample.get("player_stats", {}),
            visible_creatures=sample.get("creatures", []),
        )

    def _wait_for_result(self, action_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + self.action_timeout
        while time.monotonic() < deadline:
            result = self._request("GET", f"/live/result?action_id={quote(action_id, safe='')}")
            if result.get("status") not in ("pending", "unknown"):
                return result
            time.sleep(self.poll_interval)
        return {"status": "timeout", "error": "receipt_timeout"}

    def move(self, target: Position, action_id: str) -> ActionResult:
        before = self._last_position or target
        if self._stopped:
            return self._failure(action_id, ActionType.MOVE, before, "adapter stopped")
        try:
            before = self.observe().position
        except ConnectionError as exc:
            return self._failure(action_id, ActionType.MOVE, before, str(exc))
        if not before.adjacent_to(target):
            return self._failure(action_id, ActionType.MOVE, before, "LIVE solo admite un tile adyacente en el mismo piso")
        queued = self._request("POST", "/live/move", {"action_id": action_id, "target": target.to_dict()})
        if queued.get("status") != "queued":
            return self._failure(action_id, ActionType.MOVE, before, queued.get("error", "no se pudo encolar movimiento"))
        result = self._wait_for_result(action_id)
        observed = result.get("position")
        after = before
        if isinstance(observed, dict) and all(isinstance(observed.get(k), int) for k in ("x", "y", "z")):
            after = Position(observed["x"], observed["y"], observed["z"])
            self._last_position = after
        if result.get("confirmed") is True and after == target:
            # Require the independent periodic position feed to catch up as well.
            deadline = time.monotonic() + min(self.action_timeout, 2.5)
            while time.monotonic() < deadline:
                try:
                    sampled = self.observe().position
                    if sampled == target:
                        return ActionResult(
                            action_id=action_id, action_type=ActionType.MOVE,
                            status=ActionStatus.CONFIRMED, position_before=before,
                            position_after=sampled, mode=self.mode,
                            message="Astra y la telemetría confirmaron el tile objetivo",
                            confirmed=True, timestamp_ms=self._now_ms(),
                            metadata={"receipt": result.get("result"), "telemetry_confirmed": True},
                        )
                except ConnectionError:
                    pass
                time.sleep(self.poll_interval)
            after = self._last_position or after
            return ActionResult(
                action_id=action_id, action_type=ActionType.MOVE,
                status=ActionStatus.AMBIGUOUS, position_before=before,
                position_after=after, mode=self.mode,
                message="Astra emitió recibo, pero la telemetría periódica no confirmó el destino",
                confirmed=False, timestamp_ms=self._now_ms(),
                metadata={"receipt": result.get("result"), "telemetry_confirmed": False},
            )
        status = ActionStatus.TIMEOUT if result.get("status") == "timeout" else ActionStatus.AMBIGUOUS if result.get("status") == "ambiguous" else ActionStatus.FAILED
        return self._failure(action_id, ActionType.MOVE, before, result.get("error", result.get("result", "movimiento no confirmado")), status)

    def interact(self, npc_id: str, action_id: str) -> ActionResult:
        before = self._last_position or Position(0, 0, 0)
        return self._failure(action_id, ActionType.INTERACT, before, "LIVE NPC interaction is not implemented", ActionStatus.FAILED)

    def stop(self) -> ActionResult:
        before = self._last_position or Position(0, 0, 0)
        self._stopped = True
        action_id = f"live_stop_{self._now_ms()}"
        queued = self._request("POST", "/live/stop", {"action_id": action_id})
        if queued.get("status") != "queued":
            self._connected = False
            return self._failure(action_id, ActionType.STOP, before, queued.get("error", "no se pudo solicitar parada"))
        result = self._wait_for_result(action_id)
        observed = result.get("position")
        after = before
        if isinstance(observed, dict) and all(isinstance(observed.get(k), int) for k in ("x", "y", "z")):
            after = Position(observed["x"], observed["y"], observed["z"])
            self._last_position = after
        confirmed = result.get("confirmed") is True and result.get("result") == "stopped"
        return ActionResult(
            action_id=action_id, action_type=ActionType.STOP,
            status=ActionStatus.CONFIRMED if confirmed else ActionStatus.TIMEOUT if result.get("status") == "timeout" else ActionStatus.AMBIGUOUS,
            position_before=before, position_after=after, mode=self.mode,
            message="Astra confirmó parada" if confirmed else result.get("error", "parada sin recibo"),
            confirmed=confirmed, timestamp_ms=self._now_ms(),
        )

    def is_reachable(self) -> bool:
        return self._connected and not self._stopped

    def close(self) -> None:
        # close() evita emitir nuevas órdenes; stop() es la operación con recibo.
        self._stopped = True
