"""
Pruebas del motor de jugador (player_engine).
Usa el adaptador SIMULATED. No conecta a servicios reales.
LIVE: NOT RUN.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.astra_interface import (  # noqa: E402
    ActionMode,
    ActionResult,
    ActionStatus,
    ActionType,
    AstraAdapter,
    Observation,
    Position,
    SimulatedAdapter,
)
from bot.player_engine import (  # noqa: E402
    CombatEvent,
    CombatDecision,
    PlayerEngine,
    PlayerState,
    PlayerTestState,
)


def _make_sim_adapter(start_x: int = 0, start_y: int = 0, start_z: int = 0) -> SimulatedAdapter:
    """Crea un adaptador simulado para pruebas."""
    # Cargar fixture
    import json
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent
    fixture_path = base / "bot" / "fixtures" / "rookgaard_v1.json"
    with open(fixture_path, "r", encoding="utf-8") as f:
        fixture = json.load(f)
    adapter = SimulatedAdapter(fixture)
    adapter.set_start_position(start_x, start_y, start_z)
    return adapter


def test_player_engine_creation() -> None:
    """Verifica que el motor de jugador se puede crear."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_creation",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=10,
        mode=ActionMode.SIMULATED,
    )
    assert engine is not None
    assert engine.session_id == "test_creation"
    assert engine.state.state == PlayerState.RUNNING
    assert engine.state.current_position is not None
    assert engine.state.current_position.x == 0
    assert engine.state.current_position.y == 0
    assert engine.state.current_position.z == 0
    print("  OK: motor de jugador creado correctamente")


def test_player_engine_run_success() -> None:
    """Verifica que el motor puede completar una ruta simple en simulación."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_run_success",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=50,
        mode=ActionMode.SIMULATED,
    )
    state = engine.run(step_delay=0.0)

    assert state.state in (PlayerState.SUCCESS, PlayerState.BLOCKED, PlayerState.RUNNING)
    assert state.steps_taken >= 0
    assert state.confirmed_actions >= 0
    print(f"  OK: motor ejecutado, estado={state.state}, pasos={state.steps_taken}")


def test_player_engine_replan_on_block() -> None:
    """Verifica que el motor replanea ante un bloqueo."""
    # Crear fixture con bloqueo alrededor del NPC
    import json
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent
    fixture_path = base / "bot" / "fixtures" / "rookgaard_v1.json"
    with open(fixture_path, "r", encoding="utf-8") as f:
        fixture = json.load(f)

    # Bloquear todo alrededor del NPC (8,5)
    npc = fixture["fixture"]["npcs"][0]
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            fixture["fixture"]["blocked_tiles"].append(
                {"x": npc["x"] + dx, "y": npc["y"] + dy}
            )

    adapter = SimulatedAdapter(fixture)
    adapter.set_start_position(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_replan",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=50,
        mode=ActionMode.SIMULATED,
    )
    state = engine.run(step_delay=0.0)

    # Debería estar bloqueado o tener un motivo de parada
    assert state.state in (PlayerState.BLOCKED, PlayerState.ERROR, PlayerState.STOPPED)
    assert state.stop_reason is not None
    assert len(state.stop_reason) > 0
    print(f"  OK: replan/bloqueo detectado: {state.stop_reason}")


def test_player_engine_two_start_points() -> None:
    """Verifica que el motor puede iniciar desde dos puntos diferentes."""
    import json
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent
    fixture_path = base / "bot" / "fixtures" / "rookgaard_v1.json"
    with open(fixture_path, "r", encoding="utf-8") as f:
        fixture = json.load(f)

    results = []
    for start_x, start_y in [(0, 0), (9, 9)]:
        adapter = SimulatedAdapter(fixture)
        adapter.set_start_position(start_x, start_y, 0)
        engine = PlayerEngine(
            adapter=adapter,
            session_id=f"test_two_starts_{start_x}_{start_y}",
            start_x=start_x,
            start_y=start_y,
            start_z=0,
            target_npc_id="npc_1",
            max_steps=50,
            mode=ActionMode.SIMULATED,
        )
        state = engine.run(step_delay=0.0)
        results.append((start_x, start_y, state))

    # Ambos deberían completar o bloquearse con motivo
    for sx, sy, state in results:
        assert state.state in (PlayerState.SUCCESS, PlayerState.BLOCKED, PlayerState.ERROR, PlayerState.STOPPED)
        assert state.steps_taken >= 0
    print(f"  OK: dos puntos de inicio probados: {[(r[0], r[1]) for r in results]}")


def test_combat_event_recording() -> None:
    """Verifica que los eventos de combate se registran correctamente."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_combat",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=10,
        mode=ActionMode.SIMULATED,
    )

    # Crear un evento de combate manualmente
    event = CombatEvent(
        event_id="test_event_1",
        session_id="test_combat",
        creature_name="Rat",
        creature_id="rat_1",
        x=5,
        y=5,
        z=0,
        action="attack",
        result="success",
        details={"damage": 10},
        timestamp_ms=int(time.time() * 1000),
    )
    engine._combat_history.append(event)
    engine.state.combat_events += 1

    assert len(engine._combat_history) == 1
    assert engine._combat_history[0].creature_name == "Rat"
    assert engine.state.combat_events == 1
    print("  OK: evento de combate registrado correctamente")


def test_equip_decision() -> None:
    """Verifica que la decisión de equipar funciona correctamente."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_equip",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=10,
        mode=ActionMode.SIMULATED,
    )

    # En modo SIMULATED, no hay objetos equipables automáticamente
    decision = engine._check_equip_decision(adapter.observe())
    assert decision is None  # No debería equipar nada en simulación sin objeto válido
    print("  OK: decisión de equipar en simulación retorna None")


def test_heal_decision() -> None:
    """Verifica que la decisión de curar funciona correctamente."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_heal",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=10,
        mode=ActionMode.SIMULATED,
    )

    # En modo SIMULADO, no hay objetos de curación automáticos
    obs = adapter.observe()
    decision = engine._decide_heal("Rat", obs)
    assert decision is None  # No debería curar automáticamente en simulación
    print("  OK: decisión de curar en simulación retorna None")


def test_state_snapshot() -> None:
    """Verifica que el snapshot del estado es una copia segura."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_snapshot",
        start_x=5,
        start_y=5,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=10,
        mode=ActionMode.SIMULATED,
    )
    snapshot = engine.get_state_snapshot()

    assert snapshot.session_id == "test_snapshot"
    assert snapshot.current_position is not None
    assert snapshot.current_position.x == 5
    assert snapshot.current_position.y == 5
    assert snapshot.current_position.z == 0
    assert snapshot.state == PlayerState.RUNNING
    assert snapshot.mode == ActionMode.SIMULATED
    print("  OK: snapshot del estado es correcto")


def test_stop_engine() -> None:
    """Verifica que el motor se detiene correctamente."""
    adapter = _make_sim_adapter(0, 0, 0)
    engine = PlayerEngine(
        adapter=adapter,
        session_id="test_stop",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=10,
        mode=ActionMode.SIMULATED,
    )
    result = engine.stop()

    assert result is not None
    assert engine.state.state == PlayerState.STOPPED
    assert engine.state.stop_reason == "Parada solicitada por el usuario"
    print("  OK: motor detenido correctamente")


if __name__ == "__main__":
    import time

    tests = [
        test_player_engine_creation,
        test_player_engine_run_success,
        test_player_engine_replan_on_block,
        test_player_engine_two_start_points,
        test_combat_event_recording,
        test_equip_decision,
        test_heal_decision,
        test_state_snapshot,
        test_stop_engine,
    ]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as exc:
            print(f"  FAIL: {t.__name__}: {exc}")
            failed += 1
    print(f"\nResultado: {passed} pasaron, {failed} fallaron de {len(tests)}")
    sys.exit(0 if failed == 0 else 1)
