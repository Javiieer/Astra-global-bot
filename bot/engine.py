"""
Motor del bot — FASE 1 MVP.

Ciclo: observar → planear → actuar → verificar → replanear.
- Observar: lee el estado actual a través del adaptador Astra.
- Planear: calcula el siguiente paso hacia el objetivo usando BFS sobre el fixture.
- Actuar: envía una acción (mover o interactuar) con ID de acción único.
- Verificar: confirma que el resultado fue exitoso (no solo enviado).
- Replanear: si falló, recalcula desde el estado actual; si no hay salida, se detiene con motivo.

Límites: max_steps y max_retries por acción. Una acción enviada no cuenta como paso confirmado.
Soporte para ejecución paso a paso con delay (step_delay) para que un panel pueda
observar los avances en tiempo real.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

from bot.astra_interface import (
    ActionMode,
    ActionResult,
    ActionStatus,
    ActionType,
    AstraAdapter,
    Observation,
    Position,
)


@dataclass
class PlanStep:
    action_type: ActionType
    target: Optional[Position] = None
    npc_id: Optional[str] = None
    action_id: str = ""


@dataclass
class BotState:
    session_id: str
    mode: ActionMode
    current_position: Position
    goal_npc_id: str
    goal_npc_name: str
    max_steps: int
    max_retries: int
    steps_taken: int = 0
    confirmed_actions: int = 0
    status: str = "running"  # running | success | stopped | blocked | error
    stop_reason: Optional[str] = None
    last_result: Optional[ActionResult] = None
    path_taken: list[Position] = field(default_factory=list)
    replans: int = 0


class BotEngine:
    def __init__(
        self,
        adapter: AstraAdapter,
        fixture: dict[str, Any],
        goal: dict[str, Any],
        session_id: str,
    ) -> None:
        self.adapter = adapter
        self.fixture = fixture
        self.goal = goal
        self.session_id = session_id
        self._lock = threading.Lock()

        f = fixture["fixture"]
        self._blocked = {(t["x"], t["y"]) for t in f.get("blocked_tiles", [])}
        self._npcs = {n["id"]: n for n in f.get("npcs", [])}
        self._size = f["size"]

        g = goal["goal"]
        self.goal_npc_id = g["target_npc_id"]
        self.goal_npc_name = g.get("target_npc_name", "")
        self.max_steps = g.get("max_steps", 50)
        self.max_retries = g.get("max_retries_per_action", 3)

        initial_pos = adapter.observe().position
        self.state = BotState(
            session_id=session_id,
            mode=adapter.mode,
            current_position=initial_pos,
            goal_npc_id=self.goal_npc_id,
            goal_npc_name=self.goal_npc_name,
            max_steps=self.max_steps,
            max_retries=self.max_retries,
        )

    # ------------------------------------------------------------------
    # Ciclo principal
    # ------------------------------------------------------------------

    def run(self, step_delay: float = 0.0) -> BotState:
        while True:
            with self._lock:
                if self.state.status != "running":
                    break

                if self.state.steps_taken >= self.max_steps:
                    self.state.status = "blocked"
                    self.state.stop_reason = f"max_steps ({self.max_steps}) exceeded"
                    break

                obs = self.adapter.observe()
                self.state.current_position = obs.position

                npc = self._npcs.get(self.goal_npc_id)
                if not npc:
                    self.state.status = "error"
                    self.state.stop_reason = f"goal npc {self.goal_npc_id} not found in fixture"
                    break

                npc_pos = Position(npc["x"], npc["y"], npc["z"])

                # Verificar si ya está adyacente o en la casilla del NPC
                if obs.position == npc_pos or obs.position.adjacent_to(npc_pos):
                    result = self._act_interact(npc_id=self.goal_npc_id)
                    if result.is_success():
                        self.state.status = "success"
                        self.state.last_result = result
                    else:
                        self.state.status = "blocked"
                        self.state.stop_reason = (
                            f"adjacent to npc but interaction failed: {result.message}"
                        )
                        self.state.last_result = result
                    break

                # Planear siguiente movimiento
                plan = self._plan_step(obs.position, npc_pos)
                if plan is None:
                    self.state.status = "blocked"
                    self.state.stop_reason = "no walkable path to target npc"
                    break

                result = self._act_move(plan)
                self.state.last_result = result

                if result.is_success():
                    self.state.steps_taken += 1
                    self.state.confirmed_actions += 1
                    self.state.current_position = result.position_after
                    self.state.path_taken.append(result.position_after)

                    # Después de mover, verificar si ya está al alcance del NPC
                    after = result.position_after
                    if after == npc_pos or after.adjacent_to(npc_pos):
                        interact_result = self._act_interact(npc_id=self.goal_npc_id)
                        self.state.last_result = interact_result
                        if interact_result.is_success():
                            self.state.status = "success"
                            self.state.confirmed_actions += 1
                        else:
                            self.state.status = "blocked"
                            self.state.stop_reason = (
                                f"adjacent to npc but interaction failed: {interact_result.message}"
                            )
                        break
                else:
                    self.state.replans += 1
                    if self.state.replans > self.max_steps:
                        self.state.status = "blocked"
                        self.state.stop_reason = "too many replans without progress"
                        break

            if step_delay > 0:
                time.sleep(step_delay)

        with self._lock:
            return self.state

    def stop(self) -> ActionResult:
        """Detiene el bot: cancela lo pendiente y no emite más acciones."""
        with self._lock:
            result = self.adapter.stop()
            self.state.status = "stopped"
            self.state.stop_reason = "user requested stop"
            self.state.last_result = result
            return result

    def get_state_snapshot(self) -> BotState:
        """Devuelve una copia segura del estado actual para lecturas concurrentes."""
        with self._lock:
            return BotState(
                session_id=self.state.session_id,
                mode=self.state.mode,
                current_position=Position(
                    self.state.current_position.x,
                    self.state.current_position.y,
                    self.state.current_position.z,
                ),
                goal_npc_id=self.state.goal_npc_id,
                goal_npc_name=self.state.goal_npc_name,
                max_steps=self.state.max_steps,
                max_retries=self.state.max_retries,
                steps_taken=self.state.steps_taken,
                confirmed_actions=self.state.confirmed_actions,
                status=self.state.status,
                stop_reason=self.state.stop_reason,
                last_result=self.state.last_result,
                path_taken=list(self.state.path_taken),
                replans=self.state.replans,
            )

    # ------------------------------------------------------------------
    # Planificación (BFS sobre el fixture, sin rutas escritas en JSON)
    # ------------------------------------------------------------------

    def _plan_step(self, current: Position, target: Position) -> Optional[PlanStep]:
        """Calcula el siguiente paso hacia el target usando BFS. No usa rutas escritas."""
        path = self._bfs(current, target)
        if not path or len(path) < 2:
            return None
        next_pos = path[1]
        action_id = f"{self.session_id}_move_{self.state.steps_taken}_{self.state.replans}"
        return PlanStep(
            action_type=ActionType.MOVE,
            target=next_pos,
            action_id=action_id,
        )

    def _bfs(self, start: Position, target: Position) -> list[Position]:
        """Breadth-first search sobre el grafo de tiles caminables."""
        queue: deque[tuple[Position, list[Position]]] = deque([(start, [start])])
        visited: set[tuple[int, int]] = {(start.x, start.y)}

        while queue:
            current, path = queue.popleft()
            if current == target:
                return path

            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                nx, ny = current.x + dx, current.y + dy
                if (
                    0 <= nx < self._size["width"]
                    and 0 <= ny < self._size["height"]
                    and (nx, ny) not in self._blocked
                    and (nx, ny) not in visited
                ):
                    visited.add((nx, ny))
                    queue.append((Position(nx, ny, current.z), path + [Position(nx, ny, current.z)]))

        return []

    # ------------------------------------------------------------------
    # Acción y verificación
    # ------------------------------------------------------------------

    def _act_move(self, plan: PlanStep) -> ActionResult:
        assert plan.target is not None
        retries = 0
        while retries <= self.max_retries:
            result = self.adapter.move(plan.target, plan.action_id)
            if result.status == ActionStatus.CONFIRMED:
                return result
            retries += 1
        return result

    def _act_interact(self, npc_id: str) -> ActionResult:
        retries = 0
        while retries <= self.max_retries:
            action_id = f"{self.session_id}_interact_{npc_id}"
            result = self.adapter.interact(npc_id, action_id)
            if result.status == ActionStatus.CONFIRMED:
                return result
            retries += 1
        return result
