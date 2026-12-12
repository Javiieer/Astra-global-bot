"""
Motor del jugador tester para el Global 8.60.

Capacidades:
  - Navegar y replanear ante bloqueos
  - Hablar con un NPC
  - Elegir encuentro y combatir
  - Curarse o huir según estado y equipamiento
  - Equipar una mejora solo si es válida

No ruta fija, no GM, no writes directos al juego/DB, no LLM por paso.
Usa adaptador tipado (SIMULATED o LIVE). Fallo cerrado cuando no hay
telemetría/confirmación o se pulsa Parar.

LIVE: desarmado hasta validación manual de Javier.
"""

from __future__ import annotations

import json
import heapq
import math
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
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
from bot.nexamap_adapter import (
    NexaMapAdapter,
    TileClassification,
    tile_to_walkable_status,
)


class PlayerState(str, Enum):
    RUNNING = "running"
    SUCCESS = "success"
    STOPPED = "stopped"
    BLOCKED = "blocked"
    ERROR = "error"


@dataclass
class CombatEvent:
    """Evento de combate para trazabilidad."""
    event_id: str
    session_id: str
    creature_name: str
    creature_id: Optional[str]
    x: int
    y: int
    z: int
    action: str  # 'attack', 'heal', 'flee', 'equip'
    result: str  # 'success', 'failed', 'ambiguous'
    details: dict[str, Any]
    timestamp_ms: int = 0


@dataclass
class PlayerTestState:
    """Estado del jugador tester."""
    session_id: str
    start_x: int
    start_y: int
    start_z: int
    target_npc_id: Optional[str]
    state: PlayerState = PlayerState.RUNNING
    stop_reason: Optional[str] = None
    steps_taken: int = 0
    confirmed_actions: int = 0
    replans: int = 0
    combat_events: int = 0
    heal_events: int = 0
    flee_events: int = 0
    equip_events: int = 0
    path_taken: list[Position] = field(default_factory=list)
    mode: ActionMode = ActionMode.SIMULATED
    current_position: Optional[Position] = None
    current_hp: Optional[int] = None
    current_mana: Optional[int] = None
    equipped_item: Optional[str] = None
    last_combat_event: Optional[CombatEvent] = None
    created_at: float = field(default_factory=time.time)
    ended_at: Optional[float] = None


@dataclass
class CombatDecision:
    """Decisión de combate del motor."""
    action: str  # 'attack', 'heal', 'flee', 'equip', 'wait'
    creature_name: str
    reason: str
    confidence: float  # 0.0 a 1.0


class PlayerEngine:
    """
    Motor del jugador tester.

    Observa -> elige objetivo -> planea -> actúa (adaptador tipado) -> verifica.
    Fallo cerrado: si no hay telemetría o confirmación, no avanza.
    """

    def __init__(
        self,
        adapter: AstraAdapter,
        world_indexer=None,  # NexaMapAdapter o similar
        session_id: Optional[str] = None,
        start_x: int = 0,
        start_y: int = 0,
        start_z: int = 0,
        target_npc_id: Optional[str] = None,
        max_steps: int = 100,
        max_retries: int = 3,
        mode: ActionMode = ActionMode.SIMULATED,
        db_path: Optional[str | Path] = None,
    ) -> None:
        self.adapter = adapter
        self.world_indexer = world_indexer
        self.session_id = session_id or str(uuid.uuid4())
        self.start_x = start_x
        self.start_y = start_y
        self.start_z = start_z
        self.target_npc_id = target_npc_id
        self.max_steps = max_steps
        self.max_retries = max_retries
        self.mode = mode

        self.state = PlayerTestState(
            session_id=self.session_id,
            start_x=start_x,
            start_y=start_y,
            start_z=start_z,
            target_npc_id=target_npc_id,
            mode=mode,
        )

        # Configurar posición inicial del adaptador si tiene el método
        if hasattr(adapter, 'set_start_position'):
            adapter.set_start_position(start_x, start_y, start_z)

        # Obtener posición inicial del adaptador
        try:
            initial_obs = adapter.observe()
            if initial_obs.position:
                self.state.current_position = initial_obs.position
        except Exception:
            pass  # Si el adaptador no puede observar, la posición queda None

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._db_path = Path(db_path) if db_path else None

        # Estado de combate/equipamiento
        self._combat_history: list[CombatEvent] = []
        self._known_creatures: dict[str, dict[str, Any]] = {}  # name -> {id, x, y, z, hp, threat}
        self._available_items: dict[str, Any] = {}  # item_name -> {id, type, equip_slot}
        self._current_target: Optional[str] = None
        self._map_walkability: dict[tuple[int, int, int], TileClassification] = {}
        self._sim_walkable: set[tuple[int, int, int]] = set()
        self._sim_blocked: set[tuple[int, int, int]] = set()
        if self.mode == ActionMode.SIMULATED:
            try:
                initial_map = adapter.observe()
                self._sim_walkable = {(p.x, p.y, p.z) for p in initial_map.walkable_tiles}
                self._sim_blocked = {(p.x, p.y, p.z) for p in initial_map.blocked_tiles}
            except Exception:
                # Missing map evidence remains UNKNOWN and cannot authorize a step.
                pass

    # ------------------------------------------------------------------
    # Ciclo principal
    # ------------------------------------------------------------------

    def run(self, step_delay: float = 0.0) -> PlayerTestState:
        """Ejecuta el ciclo principal del jugador tester."""
        while True:
            with self._lock:
                if self._stop_event.is_set():
                    self.state.state = PlayerState.STOPPED
                    self.state.stop_reason = "Parada solicitada por el usuario"
                    return self.state

                # Observar estado actual; un puente caído termina con causa visible,
                # nunca deja una excepción suelta en el hilo del scout.
                try:
                    obs = self.adapter.observe()
                except Exception as exc:
                    self.state.state = PlayerState.ERROR
                    self.state.stop_reason = f"observación falló: {type(exc).__name__}: {exc}"
                    self.state.ended_at = time.time()
                    return self.state
                self.state.current_position = obs.position
                stats = obs.player_stats
                health = stats.get("health")
                mana = stats.get("mana")
                self.state.current_hp = health if isinstance(health, int) and not isinstance(health, bool) else None
                self.state.current_mana = mana if isinstance(mana, int) and not isinstance(mana, bool) else None

                # Si no hay posición válida, fallo cerrado
                if obs.position is None:
                    self.state.state = PlayerState.ERROR
                    self.state.stop_reason = "No se pudo obtener posición del personaje"
                    return self.state

                # Verificar si hay parada solicitada
                if self._stop_event.is_set():
                    self.state.state = PlayerState.STOPPED
                    self.state.stop_reason = "Parada solicitada por el usuario"
                    return self.state

                # Elegir objetivo y planear
                decision = self._decide_next_action(obs)
                if decision is None:
                    self.state.state = PlayerState.BLOCKED
                    self.state.stop_reason = "No se pudo decidir siguiente acción"
                    return self.state

                # Actuar
                result = self._execute_action(decision, obs)
                self.state.last_combat_event = result.get("combat_event") if isinstance(result, dict) else None

                # A decision is not an executed action. Unsupported adapter
                # capabilities must stop the run instead of retrying forever
                # or being recorded as successful.
                if result.get("unsupported"):
                    self.state.state = PlayerState.BLOCKED
                    self.state.stop_reason = result["unsupported"]
                    self.state.ended_at = time.time()
                    return self.state

                action_result = result.get("action_result")
                if (not result.get("confirmed", False) and self.mode == ActionMode.LIVE
                        and isinstance(action_result, ActionResult)
                        and action_result.status in (ActionStatus.TIMEOUT, ActionStatus.AMBIGUOUS)):
                    self.state.state = PlayerState.BLOCKED
                    self.state.stop_reason = (
                        f"acción LIVE sin confirmación segura ({action_result.status.value}): "
                        f"{action_result.message}"
                    )
                    self.state.ended_at = time.time()
                    return self.state

                # Verificar resultado
                if result.get("confirmed", False):
                    self.state.confirmed_actions += 1
                    if decision.get("type") == "move":
                        self.state.steps_taken += 1
                        self.state.path_taken.append(decision["target"])
                        self.state.current_position = decision["target"]
                    elif decision.get("type") == "heal":
                        self.state.heal_events += 1
                    elif decision.get("type") == "flee":
                        self.state.flee_events += 1
                    elif decision.get("type") == "equip":
                        self.state.equip_events += 1
                    elif decision.get("type") == "combat":
                        self.state.combat_events += 1
                else:
                    self.state.replans += 1

                # Verificar si se llegó al objetivo
                if self._check_goal_reached(obs):
                    self.state.state = PlayerState.SUCCESS
                    self.state.stop_reason = "Objetivo alcanzado"
                    return self.state

                # Verificar límites
                if self.state.steps_taken >= self.max_steps:
                    self.state.state = PlayerState.BLOCKED
                    self.state.stop_reason = f"max_steps ({self.max_steps}) excedido"
                    return self.state

                if self.state.replans > self.max_steps * 2:
                    self.state.state = PlayerState.BLOCKED
                    self.state.stop_reason = "demasiados replans sin progreso"
                    return self.state

            if step_delay > 0:
                time.sleep(step_delay)

        return self.state

    def stop(self) -> ActionResult:
        """Detiene el jugador tester."""
        with self._lock:
            self._stop_event.set()
            try:
                result = self.adapter.stop()
            except Exception as exc:
                before = self.state.current_position or Position(0, 0, 0)
                result = ActionResult(
                    action_id=f"stop_{self.session_id}", action_type=ActionType.STOP,
                    status=ActionStatus.AMBIGUOUS if self.mode == ActionMode.LIVE else ActionStatus.FAILED,
                    position_before=before, position_after=before, mode=self.mode,
                    message=f"falló la solicitud de parada: {type(exc).__name__}: {exc}",
                    confirmed=False, timestamp_ms=int(time.time() * 1000),
                )
            self.state.state = PlayerState.STOPPED if result.is_success() else PlayerState.ERROR
            self.state.stop_reason = "Parada solicitada por el usuario"
            self.state.last_combat_event = None
            return result

    def get_state_snapshot(self) -> PlayerTestState:
        """Devuelve una copia segura del estado actual."""
        with self._lock:
            return PlayerTestState(
                session_id=self.state.session_id,
                start_x=self.state.start_x,
                start_y=self.state.start_y,
                start_z=self.state.start_z,
                target_npc_id=self.state.target_npc_id,
                state=self.state.state,
                stop_reason=self.state.stop_reason,
                steps_taken=self.state.steps_taken,
                confirmed_actions=self.state.confirmed_actions,
                replans=self.state.replans,
                combat_events=self.state.combat_events,
                heal_events=self.state.heal_events,
                flee_events=self.state.flee_events,
                equip_events=self.state.equip_events,
                path_taken=list(self.state.path_taken),
                mode=self.state.mode,
                current_position=Position(
                    self.state.current_position.x,
                    self.state.current_position.y,
                    self.state.current_position.z,
                ) if self.state.current_position else None,
                current_hp=self.state.current_hp,
                current_mana=self.state.current_mana,
                equipped_item=self.state.equipped_item,
                last_combat_event=self.state.last_combat_event,
                created_at=self.state.created_at,
                ended_at=self.state.ended_at,
            )

    # ------------------------------------------------------------------
    # Toma de decisiones
    # ------------------------------------------------------------------

    def _decide_next_action(self, obs: Observation) -> Optional[dict[str, Any]]:
        """Decide la siguiente acción basada en el estado observado."""
        # 1. Si hay una criatura hostil cercana, decidir combate/huir/curar
        hostile = self._find_hostile_creature(obs)
        if hostile:
            decision = self._decide_combat_action(hostile, obs)
            if decision:
                return decision

        # 2. Si hay un NPC objetivo y está cerca, interactuar
        if self.target_npc_id:
            npc = self._find_npc(obs, self.target_npc_id)
            if npc:
                npc_position = Position(npc["x"], npc["y"], npc["z"])
                if obs.position == npc_position or obs.position.adjacent_to(npc_position):
                    return {
                        "type": "interact",
                        "npc_id": self.target_npc_id,
                        "target": npc_position,
                        "reason": f"Adyacente a NPC {self.target_npc_id}",
                    }

                # Planear ruta hacia el NPC
                return self._plan_move_to(
                    obs.position, Position(npc["x"], npc["y"], npc["z"]), obs
                )

        # 3. Si no hay objetivo específico, explorar de forma conservadora
        return self._plan_explore(obs.position, obs)

    def _find_hostile_creature(self, obs: Observation) -> Optional[dict[str, Any]]:
        """Busca una criatura hostil cerca del personaje."""
        for creature in obs.visible_creatures:
            if creature.get("is_monster") is not True:
                continue
            name = creature.get("name", "").lower()
            # Criaturas hostiles comunes en Rookgaard
            hostile_names = ["rat", "rotworm", "cave rat", "spider", "scarab", "skeleton", "orc"]
            if any(h in name for h in hostile_names):
                return creature
        return None

    def _find_npc(self, obs: Observation, npc_id: str) -> Optional[dict[str, Any]]:
        """Busca un NPC específico en la observación."""
        for npc in obs.visible_npcs:
            if npc.get("id") == npc_id or npc.get("name", "").lower() == npc_id.lower():
                return npc
        return None

    def _decide_combat_action(
        self, creature: dict[str, Any], obs: Observation
    ) -> Optional[dict[str, Any]]:
        """Decide la acción de combate basada en el estado del personaje."""
        creature_name = creature.get("name", "desconocida")
        distance = self._distance(obs.position, Position(
            creature.get("x", obs.position.x),
            creature.get("y", obs.position.y),
            creature.get("z", obs.position.z),
        ))

        # Registrar criatura conocida
        self._known_creatures[creature_name] = {
            "id": creature.get("id"),
            "x": creature.get("x", obs.position.x),
            "y": creature.get("y", obs.position.y),
            "z": creature.get("z", obs.position.z),
            "last_seen": time.time(),
        }

        # Decisión conservadora:
        # - Si está muy cerca (distancia 0 o 1) y tenemos HP bajo, huir
        # - Si tenemos objeto de curación válido, curar
        # - Si tenemos arma equipable válida, equipar y atacar
        # - Si no, atacar con lo disponible
        # - Si todo falla, huir

        # Verificar si tenemos mejora de equipamiento válida
        equip_decision = self._check_equip_decision(obs)
        if equip_decision:
            return equip_decision

        # Preferir porcentaje para que los umbrales escalen con el máximo HP.
        hp = obs.player_stats.get("health")
        max_hp = obs.player_stats.get("max_health")
        hp_ratio = hp / max_hp if isinstance(hp, (int, float)) and isinstance(max_hp, (int, float)) and max_hp > 0 else None

        # Verificar si necesitamos curar; el adaptador LIVE rechazará la acción
        # hasta que haya un consumible y un recibo real implementados.
        if hp_ratio is not None and hp_ratio < 0.30:
            heal_decision = self._decide_heal(creature_name, obs)
            if heal_decision:
                return heal_decision

        # Si está muy cerca y no podemos curar, huir
        if distance <= 1 and (hp_ratio is None or hp_ratio < 0.50):
            return {
                "type": "flee",
                "creature_name": creature_name,
                "target": self._calculate_flee_position(obs.position, creature),
                "reason": f"Huyendo de {creature_name} (HP bajo)",
                "confidence": 0.8,
            }

        # Atacar
        return {
            "type": "combat",
            "creature_name": creature_name,
            "target": Position(
                creature.get("x", obs.position.x),
                creature.get("y", obs.position.y),
                creature.get("z", obs.position.z),
            ),
            "reason": f"Atacando a {creature_name}",
            "confidence": 0.6,
        }

    def _check_equip_decision(self, obs: Observation) -> Optional[dict[str, Any]]:
        """Decide si equipar una mejora válida."""
        if self.state.equipped_item is not None:
            return None  # Ya tiene algo equipado

        # Buscar objetos equipables disponibles (en modo SIMULADO no hay inventario real)
        # En modo LIVE, se obtendría del inventario del personaje
        if self.mode == ActionMode.SIMULATED:
            # En simulación, no equipar automáticamente sin objeto válido conocido
            return None

        # En modo LIVE, consultar inventario y equipar si es válido
        # Esto requeriría interacción con el cliente real
        return None

    def _decide_heal(self, creature_name: str, obs: Observation) -> Optional[dict[str, Any]]:
        """Decide si curarse."""
        # En modo SIMULADO, no hay objetos de curación disponibles
        if self.mode == ActionMode.SIMULATED:
            return None

        # En modo LIVE, verificar si tiene runas/pociones de curación
        # y usar una si es válida
        return {
            "type": "heal",
            "creature_name": creature_name,
            "target": obs.position,
            "reason": f"Curándose antes de enfrentar a {creature_name}",
            "confidence": 0.7,
        }

    def _calculate_flee_position(self, current: Position, creature: dict[str, Any]) -> Position:
        """Calcula una posición para huir de una criatura."""
        cx = creature.get("x", current.x)
        cy = creature.get("y", current.y)
        cz = creature.get("z", current.z)

        # Moverse en dirección opuesta a la criatura
        dx = current.x - cx
        dy = current.y - cy
        if dx == 0 and dy == 0:
            dx, dy = 1, 0  # dirección por defecto

        # Normalizar a paso unitario
        if abs(dx) > abs(dy):
            dy = 0
            dx = 1 if dx > 0 else -1
        else:
            dx = 0
            dy = 1 if dy > 0 else -1

        return Position(current.x + dx, current.y + dy, current.z)

    def _tile_walkability(self, pos: Position, obs: Optional[Observation]) -> TileClassification:
        key = (pos.x, pos.y, pos.z)
        cacheable = self.world_indexer is not None or self.mode == ActionMode.SIMULATED
        if cacheable and key in self._map_walkability:
            return self._map_walkability[key]

        if self.world_indexer:
            try:
                result = self.world_indexer.tile_get(pos.x, pos.y, pos.z)
                if result.ok and result.data:
                    classification = result.data.classification
                else:
                    classification = TileClassification.UNKNOWN
            except Exception:
                classification = TileClassification.UNKNOWN
        elif self.mode == ActionMode.SIMULATED:
            if key in self._sim_walkable:
                classification = TileClassification.WALKABLE_CANDIDATE
            elif key in self._sim_blocked:
                classification = TileClassification.BLOCKED
            else:
                classification = TileClassification.ABSENT
        elif obs is not None:
            if any((tile.x, tile.y, tile.z) == key for tile in obs.walkable_tiles):
                classification = TileClassification.WALKABLE_CANDIDATE
            elif any((tile.x, tile.y, tile.z) == key for tile in obs.blocked_tiles):
                classification = TileClassification.BLOCKED
            else:
                classification = TileClassification.UNKNOWN
        else:
            classification = TileClassification.UNKNOWN

        if cacheable:
            self._map_walkability[key] = classification
        return classification

    def _plan_move_to(
        self, current: Position, target: Position, obs: Optional[Observation] = None
    ) -> dict[str, Any]:
        """Busca una ruta del mismo piso; solo cruza casillas confirmadas como candidatas."""
        if current.z != target.z:
            return {"type": "blocked", "reason": "El destino está en otro piso; requiere transición verificada"}

        offsets = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
        goals = {
            (target.x + dx, target.y + dy, target.z)
            for dx, dy in offsets
            if self._tile_walkability(Position(target.x + dx, target.y + dy, target.z), obs)
            == TileClassification.WALKABLE_CANDIDATE
        }
        if not goals:
            return {"type": "blocked", "reason": "No hay casilla de aproximación confirmada junto al NPC"}

        start = (current.x, current.y, current.z)
        queue: list[tuple[int, int, tuple[int, int, int]]] = []
        counter = 0

        def heuristic(x: int, y: int) -> int:
            return min(max(abs(x - gx), abs(y - gy)) for gx, gy, _ in goals)

        heapq.heappush(queue, (heuristic(current.x, current.y), counter, start))
        came_from: dict[tuple[int, int, int], Optional[tuple[int, int, int]]] = {start: None}
        cost = {start: 0}
        found: Optional[tuple[int, int, int]] = None
        expanded = 0
        search_limit = max(2000, self.max_steps * 200)

        while queue and expanded < search_limit:
            _, _, here = heapq.heappop(queue)
            expanded += 1
            if here in goals:
                found = here
                break

            x, y, z = here
            for dx, dy in offsets:
                nxt = (x + dx, y + dy, z)
                if self._tile_walkability(Position(*nxt), obs) != TileClassification.WALKABLE_CANDIDATE:
                    continue
                if dx and dy:
                    # No corner cutting through a wall or an unknown tile.
                    side_a = Position(x + dx, y, z)
                    side_b = Position(x, y + dy, z)
                    if (self._tile_walkability(side_a, obs) != TileClassification.WALKABLE_CANDIDATE
                            or self._tile_walkability(side_b, obs) != TileClassification.WALKABLE_CANDIDATE):
                        continue
                new_cost = cost[here] + 1
                if new_cost >= cost.get(nxt, 2**31):
                    continue
                came_from[nxt] = here
                cost[nxt] = new_cost
                counter += 1
                heapq.heappush(queue, (new_cost + heuristic(nxt[0], nxt[1]), counter, nxt))

        if found is None:
            reason = "Presupuesto de búsqueda agotado" if queue else "No existe ruta con las casillas confirmadas"
            return {"type": "blocked", "reason": reason}

        path = [found]
        while came_from[path[-1]] is not None:
            path.append(came_from[path[-1]])
        path.reverse()
        if len(path) < 2:
            return {"type": "blocked", "reason": "El scout ya está junto al NPC; no hay movimiento que planear"}

        step = Position(*path[1])
        return {
            "type": "move",
            "target": step,
            "reason": f"Ruta confirmada: siguiente casilla ({step.x},{step.y},{step.z})",
            "confidence": 0.9,
        }

    def _plan_alternative_route(self, current: Position, target: Position) -> dict[str, Any]:
        """Planea una ruta alternativa cuando el objetivo directo está bloqueado."""
        # Intentar moverse en dirección perpendicular
        alternatives = [
            Position(current.x + 1, current.y, current.z),
            Position(current.x - 1, current.y, current.z),
            Position(current.x, current.y + 1, current.z),
            Position(current.x, current.y - 1, current.z),
        ]

        for alt in alternatives:
            if self.world_indexer:
                tile_result = self.world_indexer.tile_get(alt.x, alt.y, alt.z)
                if tile_result.ok and tile_result.data:
                    tile = tile_result.data
                    if tile.classification != TileClassification.BLOCKED:
                        return {
                            "type": "move",
                            "target": alt,
                            "reason": f"Ruta alternativa bloqueada, moviendo a ({alt.x},{alt.y})",
                            "confidence": 0.5,
                        }

        return {
            "type": "move",
            "target": alternatives[0],
            "reason": "Bloqueo total, intentando ruta alternativa",
            "confidence": 0.3,
        }

    def _plan_explore(self, current: Position, obs: Optional[Observation] = None) -> dict[str, Any]:
        """Explora solo a una casilla vecina confirmada; jamás adivina un tile."""
        directions = [
            Position(current.x + 1, current.y, current.z),
            Position(current.x, current.y + 1, current.z),
            Position(current.x - 1, current.y, current.z),
            Position(current.x, current.y - 1, current.z),
        ]
        for alt in directions:
            if self._tile_walkability(alt, obs) == TileClassification.WALKABLE_CANDIDATE:
                return {"type": "move", "target": alt,
                        "reason": "Explorando tile confirmado como caminable", "confidence": 0.4}
        return {"type": "blocked", "reason": "Sin vecino con transitabilidad confirmada para explorar"}

    def _execute_action(
        self, decision: dict[str, Any], obs: Observation
    ) -> dict[str, Any]:
        """Ejecuta una acción usando el adaptador tipado."""
        action_type = decision.get("type")

        if action_type == "move":
            target = decision.get("target")
            if not target:
                return {"confirmed": False, "error": "Sin objetivo de movimiento"}
            action_id = f"{self.session_id}_move_{self.state.steps_taken}_{self.state.replans}"
            result = self.adapter.move(target, action_id)
            return {
                "confirmed": result.is_success(),
                "action_result": result,
                "combat_event": None,
            }

        elif action_type == "interact":
            npc_id = decision.get("npc_id")
            if not npc_id:
                return {"confirmed": False, "error": "Sin NPC objetivo"}
            action_id = f"{self.session_id}_interact_{npc_id}"
            result = self.adapter.interact(npc_id, action_id)
            return {
                "confirmed": result.is_success(),
                "action_result": result,
                "combat_event": None,
            }

        elif action_type == "combat":
            return {
                "confirmed": False,
                "unsupported": "Combate bloqueado: el adaptador no implementa ataque confirmado",
            }

        elif action_type == "heal":
            return {
                "confirmed": False,
                "unsupported": "Curación bloqueada: no hay acción de curar confirmable en el adaptador",
            }

        elif action_type == "flee":
            creature_name = decision.get("creature_name", "")
            target = decision.get("target")
            if not target:
                return {"confirmed": False, "error": "Sin objetivo de huida"}
            action_id = f"{self.session_id}_flee_{int(time.time() * 1000)}"
            result = self.adapter.move(target, action_id)
            combat_event = CombatEvent(
                event_id=action_id,
                session_id=self.session_id,
                creature_name=creature_name,
                creature_id=None,
                x=target.x,
                y=target.y,
                z=target.z,
                action="flee",
                result="success" if result.is_success() else "failed",
                details={"decision": decision},
                timestamp_ms=int(time.time() * 1000),
            )
            self._combat_history.append(combat_event)
            return {
                "confirmed": result.is_success(),
                "action_result": result,
                "combat_event": combat_event,
            }

        elif action_type == "equip":
            return {
                "confirmed": False,
                "unsupported": "Equipamiento bloqueado: no hay acción de equipar confirmable en el adaptador",
            }

        elif action_type == "blocked":
            return {"confirmed": False, "unsupported": decision.get("reason", "Ruta bloqueada sin causa detallada")}

        else:
            return {"confirmed": False, "error": f"Acción desconocida: {action_type}"}

    def _distance(self, a: Position, b: Position) -> float:
        """Calcula distancia Manhattan entre dos posiciones."""
        return abs(a.x - b.x) + abs(a.y - b.y) + abs(a.z - b.z)

    def _check_goal_reached(self, obs: Observation) -> bool:
        """Verifica si se ha alcanzado el objetivo."""
        if not self.target_npc_id:
            return False

        npc = self._find_npc(obs, self.target_npc_id)
        if not npc:
            return False

        npc_pos = Position(npc["x"], npc["y"], npc["z"])
        return obs.position == npc_pos or obs.position.adjacent_to(npc_pos)

    def _distance(self, a: Position, b: Position) -> float:
        return abs(a.x - b.x) + abs(a.y - b.y) + abs(a.z - b.z)
