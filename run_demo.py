"""
run_demo.py — FASE 1 MVP astra-global-bot.

Ejecuta la demo reproducible del bot:
  - Carga el fixture de Rookgaard y el objetivo JSON v1.
  - Usa el adaptador simulado (SIMULATED).
  - Ejecuta el ciclo observar → planear → actuar → verificar → replanear.
  - Registra sesión, acciones, resultados y rutas en SQLite.
  - Imprime el resultado final.

No se conecta a Astra, TFS, MyAAC ni MariaDB. Todo es local y simulado.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

# Asegurar que se puedan importar los paquetes locales
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.astra_interface import ActionMode, SimulatedAdapter
from bot.engine import BotEngine
from storage.repository import BotRepository


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_session(
    fixture: dict,
    goal: dict,
    start_x: int,
    start_y: int,
    start_z: int,
    db_path: str,
    session_id: str | None = None,
) -> dict:
    if session_id is None:
        session_id = str(uuid.uuid4())

    repo = BotRepository(db_path)
    repo.init_schema(os.path.join(os.path.dirname(__file__), "db", "schema.sql"))

    f = fixture["fixture"]
    g = goal["goal"]

    repo.create_session(
        session_id=session_id,
        mode=ActionMode.SIMULATED,
        client_version=f["client_version"],
        fixture_revision=f["revision"],
        goal_id=g["id"],
        goal_version=g["version"],
        max_steps=g["max_steps"],
        max_retries=g["max_retries_per_action"],
    )

    adapter = SimulatedAdapter(fixture)
    adapter.set_start_position(start_x, start_y, start_z)

    engine = BotEngine(adapter, fixture, goal, session_id)
    final_state = engine.run()

    # Guardar sesión en SQLite
    repo.update_session_status(
        session_id=session_id,
        status=final_state.status,
        stop_reason=final_state.stop_reason,
        steps_taken=final_state.steps_taken,
        confirmed_actions=final_state.confirmed_actions,
        replans=final_state.replans,
        path_taken=[p.to_dict() for p in final_state.path_taken],
        ended_at=_now_iso(),
    )

    # Registrar la ruta confirmada si tuvo éxito
    if final_state.status == "success" and final_state.path_taken:
        npc_list = f["npcs"]
        npc = next(n for n in npc_list if n["id"] == g["target_npc_id"])
        route_id = f"route_{session_id}"
        repo.insert_route(
            route_id=route_id,
            session_id=session_id,
            mode=ActionMode.SIMULATED,
            client_version=f["client_version"],
            fixture_revision=f["revision"],
            start=(start_x, start_y, start_z),
            target_npc_id=g["target_npc_id"],
            target_npc_pos=(npc["x"], npc["y"], npc["z"]),
            path=[p.to_dict() for p in final_state.path_taken],
        )
        repo.confirm_route(route_id)

    repo.close()

    return {
        "session_id": session_id,
        "status": final_state.status,
        "stop_reason": final_state.stop_reason,
        "steps_taken": final_state.steps_taken,
        "confirmed_actions": final_state.confirmed_actions,
        "replans": final_state.replans,
        "path_taken": [p.to_dict() for p in final_state.path_taken],
        "mode": final_state.mode.value,
    }


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    base = Path(__file__).resolve().parent
    fixture = load_json(str(base / "bot" / "fixtures" / "rookgaard_v1.json"))
    goal = load_json(str(base / "bot" / "goals" / "go_to_npc_v1.json"))
    db_path = str(base / "data" / "bot_mvp.db")

    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    print("=" * 60)
    print("ASTRA GLOBAL BOT — FASE 1: PRIMER RECORRIDO REPRODUCIBLE")
    print("=" * 60)
    print(f"Modo: SIMULATED (adaptador simulado, sin Astra/TFS real)")
    print(f"Fixture: {fixture['fixture']['id']} v{fixture['fixture']['revision']}")
    print(f"Objetivo: {goal['goal']['id']} v{goal['goal']['version']}")
    print(f"NPC destino: {goal['goal']['target_npc_name']} ({goal['goal']['target_npc_id']})")
    print()

    # Ejecutar desde dos posiciones iniciales distintas hacia el mismo NPC
    start_positions = fixture["fixture"]["start_positions"]
    results = []

    for sp in start_positions:
        sid = f"demo_{sp['id']}"
        print(f"\n--- Sesión desde {sp['id']} ({sp['x']}, {sp['y']}, {sp['z']}) ---")
        res = run_session(
            fixture=fixture,
            goal=goal,
            start_x=sp["x"],
            start_y=sp["y"],
            start_z=sp["z"],
            db_path=db_path,
            session_id=sid,
        )
        results.append(res)
        print(f"  Estado: {res['status']}")
        print(f"  Pasos confirmados: {res['steps_taken']}")
        print(f"  Acciones confirmadas: {res['confirmed_actions']}")
        print(f"  Replanificaciones: {res['replans']}")
        print(f"  Motivo de parada: {res['stop_reason']}")
        print(f"  Ruta: {res['path_taken']}")

    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)
    same_npc = all(r["status"] == "success" for r in results)
    print(f"Mismo NPC alcanzado desde ambas posiciones: {'SÍ' if same_npc else 'NO'}")
    print(f"Base de datos: {db_path}")


if __name__ == "__main__":
    main()
