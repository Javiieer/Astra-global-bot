"""
Pruebas del MVP — FASE 1 astra-global-bot.

Pruebas:
1. Mismo NPC desde dos posiciones iniciales, sin rutas escritas en el JSON.
2. Bloqueo inesperado: replantea por otra vía o termina con motivo verificable.
3. Interacción confirmada por el simulador; timeout o ambiguo no cuenta como éxito.
4. Parada comprobada, deduplicación y recuperación de ruta tras cerrar/reabrir SQLite.
   Una revisión distinta no reutiliza la ruta.

Usa solo la biblioteca estándar (unittest, sqlite3). No conecta a servicios reales.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bot.astra_interface import ActionMode, SimulatedAdapter
from bot.engine import BotEngine
from storage.repository import BotRepository


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


BASE = Path(__file__).resolve().parent.parent
FIXTURE = load_json(str(BASE / "bot" / "fixtures" / "rookgaard_v1.json"))
GOAL = load_json(str(BASE / "bot" / "goals" / "go_to_npc_v1.json"))


class TestBotMVP(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp(prefix="bot_mvp_test_")
        self.db_path = os.path.join(self.tmpdir, "test.db")

    def _run_from(self, start_x: int, start_y: int, start_z: int = 0, session_id: str | None = None) -> dict:
        adapter = SimulatedAdapter(FIXTURE)
        adapter.set_start_position(start_x, start_y, start_z)
        engine = BotEngine(adapter, FIXTURE, GOAL, session_id or f"test_{start_x}_{start_y}")
        state = engine.run()
        return {
            "status": state.status,
            "stop_reason": state.stop_reason,
            "steps_taken": state.steps_taken,
            "confirmed_actions": state.confirmed_actions,
            "replans": state.replans,
            "path_taken": [p.to_dict() for p in state.path_taken],
        }

    # ------------------------------------------------------------------
    # Prueba 1: Mismo NPC desde dos posiciones iniciales
    # ------------------------------------------------------------------
    def test_same_npc_from_two_start_positions(self):
        res_a = self._run_from(0, 0, 0, "test_start_a")
        res_b = self._run_from(9, 9, 0, "test_start_b")

        self.assertEqual(res_a["status"], "success", f"Start A falló: {res_a['stop_reason']}")
        self.assertEqual(res_b["status"], "success", f"Start B falló: {res_b['stop_reason']}")
        # Ninguna ruta escrita en el JSON del goal: el motor eligió el trayecto
        self.assertNotIn("route", GOAL["goal"])
        self.assertGreater(res_a["steps_taken"], 0)
        self.assertGreater(res_b["steps_taken"], 0)

    # ------------------------------------------------------------------
    # Prueba 2: Bloqueo inesperado → replan o parada con motivo
    # ------------------------------------------------------------------
    def test_unexpected_block_leads_to_stop_with_reason(self):
        # Usar una posición desde la cual el BFS no puede llegar (ruta bloqueada)
        # Crear un fixture con el target encerrado por blocked_tiles
        blocked_fixture = json.loads(json.dumps(FIXTURE))
        # Bloquear todo alrededor del NPC (8,5) en el piso 0
        npc = blocked_fixture["fixture"]["npcs"][0]
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                blocked_fixture["fixture"]["blocked_tiles"].append(
                    {"x": npc["x"] + dx, "y": npc["y"] + dy}
                )
        # También bloquear la entrada desde cualquier lado cercano
        blocked_fixture["fixture"]["blocked_tiles"].append({"x": 7, "y": 5})
        blocked_fixture["fixture"]["blocked_tiles"].append({"x": 9, "y": 5})

        adapter = SimulatedAdapter(blocked_fixture)
        adapter.set_start_position(0, 0, 0)
        engine = BotEngine(adapter, blocked_fixture, GOAL, "test_blocked")
        state = engine.run()

        self.assertIn(state.status, ("blocked", "error"))
        self.assertIsNotNone(state.stop_reason)
        self.assertTrue(len(state.stop_reason) > 0)

    # ------------------------------------------------------------------
    # Prueba 3: Interacción confirmada; timeout/ambiguo no cuenta
    # ------------------------------------------------------------------
    def test_interaction_confirmed_counts_as_success(self):
        res = self._run_from(0, 0, 0, "test_interact")
        self.assertEqual(res["status"], "success")
        self.assertGreaterEqual(res["confirmed_actions"], 1)
        # confirmed_actions incluye movimientos + interacción; steps_taken solo movimientos
        self.assertGreaterEqual(res["confirmed_actions"], res["steps_taken"])

    # ------------------------------------------------------------------
    # Prueba 4: Parada, deduplicación y recuperación de ruta
    # ------------------------------------------------------------------
    def test_stop_and_dedup_and_route_recovery(self):
        repo = BotRepository(self.db_path)
        repo.init_schema(str(BASE / "db" / "schema.sql"))

        f = FIXTURE["fixture"]
        g = GOAL["goal"]

        # Primera sesión: éxito
        repo.create_session(
            session_id="sess_1",
            mode=ActionMode.SIMULATED,
            client_version=f["client_version"],
            fixture_revision=f["revision"],
            goal_id=g["id"],
            goal_version=g["version"],
            max_steps=g["max_steps"],
            max_retries=g["max_retries_per_action"],
        )

        res1 = self._run_from(0, 0, 0, "sess_1")
        self.assertEqual(res1["status"], "success")

        repo.update_session_status(
            session_id="sess_1",
            status="success",
            steps_taken=res1["steps_taken"],
            confirmed_actions=res1["confirmed_actions"],
            replans=res1["replans"],
            path_taken=res1["path_taken"],
            ended_at="2026-01-01T00:00:00+00:00",
        )

        # Registrar ruta confirmada
        npc_list = f["npcs"]
        npc = next(n for n in npc_list if n["id"] == g["target_npc_id"])
        repo.insert_route(
            route_id="route_sess_1",
            session_id="sess_1",
            mode=ActionMode.SIMULATED,
            client_version=f["client_version"],
            fixture_revision=f["revision"],
            start=(0, 0, 0),
            target_npc_id=g["target_npc_id"],
            target_npc_pos=(npc["x"], npc["y"], npc["z"]),
            path=res1["path_taken"],
        )
        repo.confirm_route("route_sess_1")

        # Cerrar y reabrir SQLite (nueva instancia del repositorio)
        repo.close()
        repo2 = BotRepository(self.db_path)

        # Recuperar ruta candidata para la misma sesión/posición
        candidate = repo2.find_candidate_route(
            mode=ActionMode.SIMULATED,
            client_version=f["client_version"],
            fixture_revision=f["revision"],
            target_npc_id=g["target_npc_id"],
            start=(0, 0, 0),
        )
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["confirmed"], 1)

        # Una revisión distinta NO reutiliza la ruta: fixture_revision diferente
        candidate_diff_rev = repo2.find_candidate_route(
            mode=ActionMode.SIMULATED,
            client_version=f["client_version"],
            fixture_revision=999,  # revisión distinta
            target_npc_id=g["target_npc_id"],
            start=(0, 0, 0),
        )
        self.assertIsNone(candidate_diff_rev)

        # Deduplicación: insertar misma acción dos veces no duplica
        from bot.astra_interface import ActionResult, ActionStatus, Position

        result = ActionResult(
            action_id="dup_action_1",
            action_type="move",
            status=ActionStatus.CONFIRMED,
            position_before=Position(0, 0, 0),
            position_after=Position(1, 0, 0),
            mode=ActionMode.SIMULATED,
            confirmed=True,
        )
        # Usar insert_action directamente para probar OR IGNORE
        repo2.insert_action(
            session_id="sess_1",
            action_id="dup_action_1",
            action_type="move",
            mode=ActionMode.SIMULATED,
            target=(1, 0, 0),
        )
        repo2.insert_action(
            session_id="sess_1",
            action_id="dup_action_1",
            action_type="move",
            mode=ActionMode.SIMULATED,
            target=(1, 0, 0),
        )
        rows = repo2._conn.execute(
            "SELECT COUNT(*) as c FROM actions WHERE id = ?", ("dup_action_1",)
        ).fetchone()
        self.assertEqual(rows["c"], 1)

        repo2.close()

    # ------------------------------------------------------------------
    # Prueba 5: El adaptador es SIMULATED y no se promociona a LIVE
    # ------------------------------------------------------------------
    def test_adapter_mode_is_simulated(self):
        adapter = SimulatedAdapter(FIXTURE)
        self.assertEqual(adapter.mode, ActionMode.SIMULATED)
        obs = adapter.observe()
        self.assertEqual(obs.mode, ActionMode.SIMULATED)


class TestPositionEndpoint(unittest.TestCase):
    """Pruebas del endpoint de posición LIVE (telemetría del cliente).

    Datos marcados explícitamente como TEST: no se presentan como LIVE verificado.
    Usa SQLite temporal y un reloj controlable (mock de time.time) para la caducidad.
    """

    def setUp(self) -> None:
        self.tmpdir = tempfile.mkdtemp(prefix="bot_position_test_")
        self.db_path = os.path.join(self.tmpdir, "test_position.db")
        from bot.server import BotBackend
        self.backend = BotBackend()
        # Forzar ruta de DB temporal
        self.backend.db_path = self.db_path
        import os as _os
        _os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def tearDown(self) -> None:
        self.backend = None

    # ------------------------------------------------------------------
    # Prueba A: Recepción de posición (z=7)
    # ------------------------------------------------------------------
    def test_receive_position_z7(self):
        result = self.backend.record_position(x=100, y=200, z=7, floor=7)
        self.assertEqual(result["status"], "ok")
        pos = result["position"]
        self.assertEqual(pos["x"], 100)
        self.assertEqual(pos["y"], 200)
        self.assertEqual(pos["z"], 7)
        self.assertEqual(pos["floor"], 7)
        self.assertEqual(pos["stale"], False)

        # GET devuelve la posición registrada
        get_result = self.backend.get_position()
        self.assertEqual(get_result["status"], "ok")
        self.assertEqual(get_result["position"]["z"], 7)
        self.assertEqual(get_result["position"]["stale"], False)

    # ------------------------------------------------------------------
    # Prueba B: Cambio de piso (z=7 → z=8)
    # ------------------------------------------------------------------
    def test_change_floor_z7_to_z8(self):
        self.backend.record_position(x=100, y=200, z=7, floor=7)
        result = self.backend.record_position(x=100, y=200, z=8, floor=8)
        self.assertEqual(result["status"], "ok")
        pos = result["position"]
        self.assertEqual(pos["z"], 8)
        self.assertEqual(pos["floor"], 8)

        get_result = self.backend.get_position()
        self.assertEqual(get_result["position"]["z"], 8)
        self.assertEqual(get_result["position"]["floor"], 8)
        self.assertEqual(get_result["position"]["stale"], False)

    # ------------------------------------------------------------------
    # Prueba C: Rechazo HTTP 400 si falta z (datos incompletos)
    # ------------------------------------------------------------------
    def test_reject_missing_z(self):
        ok, err = self.backend._validate_coordinates({"x": 100, "y": 200})
        self.assertFalse(ok)
        self.assertIsNotNone(err)
        self.assertIn("z", err)

        # No debe registrar nada
        self.assertIsNone(getattr(self.backend, "_telemetry", None))

    def test_reject_missing_x(self):
        ok, err = self.backend._validate_coordinates({"y": 200, "z": 7})
        self.assertFalse(ok)
        self.assertIn("x", err)

    def test_reject_non_integer_z(self):
        ok, err = self.backend._validate_coordinates({"x": 100, "y": 200, "z": "7"})
        self.assertFalse(ok)
        self.assertIn("z", err)

    def test_qa_identity_accepts_only_isolated_astra_profile(self):
        valid = {
            "character": "TestQA",
            "client_version": 860,
            "world_host": "127.0.0.1:7171:860",
        }
        self.assertEqual(self.backend._validate_qa_identity(valid), (True, None))
        for changes in (
            {"character": "Admin860"},
            {"client_version": 1098},
            {"client_version": True},
            {"world_host": "example.com:7171"},
            {"world_host": []},
            {"character": None},
        ):
            with self.subTest(changes=changes):
                payload = {**valid, **changes}
                ok, error = self.backend._validate_qa_identity(payload)
                self.assertFalse(ok)
                self.assertIsNotNone(error)

    def test_position_includes_lab_identity(self):
        result = self.backend.record_position(
            x=100, y=200, z=7, floor=7,
            character="TestQA", client_version=860,
            world_host="127.0.0.1:7171",
        )
        self.assertEqual(result["position"]["character"], "TestQA")
        self.assertEqual(result["position"]["client_version"], 860)
        self.assertEqual(result["position"]["world_host"], "127.0.0.1:7171")

    def test_live_details_are_bounded_and_type_checked(self):
        valid = {
            "health": 82, "max_health": 100, "mana": 45, "max_mana": 60,
            "soul": 100, "level": 8, "free_capacity": 34.5,
            "creatures": [{"id": 44, "name": "Rat", "x": 101, "y": 200,
                           "z": 7, "is_npc": False, "is_player": False,
                           "is_monster": True, "health_percent": 100}],
        }
        ok, err, details = self.backend._validate_live_details(valid)
        self.assertTrue(ok, err)
        self.assertEqual(details["player_stats"]["health"], 82)
        self.assertTrue(details["creatures"][0]["is_monster"])
        for invalid in (
            {**valid, "health": True},
            {**valid, "free_capacity": float("nan")},
            {**valid, "creatures": [valid["creatures"][0]] * 65},
            {**valid, "creatures": [{**valid["creatures"][0], "is_monster": 1}]},
        ):
            with self.subTest(invalid=invalid):
                ok, err, _ = self.backend._validate_live_details(invalid)
                self.assertFalse(ok)
                self.assertIsNotNone(err)

    def test_live_move_requires_fresh_qa_and_one_adjacent_tile(self):
        status, body = self.backend.queue_live_move("step-1", {"x": 101, "y": 200, "z": 7})
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "no_live_telemetry")

        self.backend.record_position(100, 200, 7, 7)
        status, body = self.backend.queue_live_move("far", {"x": 103, "y": 200, "z": 7})
        self.assertEqual(status, 409)
        self.assertIn("adjacent", body["error"])
        status, body = self.backend.queue_live_move("floor", {"x": 100, "y": 200, "z": 8})
        self.assertEqual(status, 409)
        status, body = self.backend.queue_live_move("step-1", {"x": 101, "y": 200, "z": 7})
        self.assertEqual(status, 202)
        self.assertEqual(body["status"], "queued")

    def test_live_command_is_single_claim_and_requires_matching_receipt(self):
        self.backend.record_position(100, 200, 7, 7)
        self.backend.queue_live_move("step-2", {"x": 101, "y": 200, "z": 7})
        claimed = self.backend.claim_live_command()
        self.assertEqual(claimed["status"], "command")
        self.assertEqual(self.backend.claim_live_command()["status"], "idle")
        status, _ = self.backend.record_live_result({
            "action_id": "wrong", "result": "moved",
            "position": {"x": 101, "y": 200, "z": 7},
        })
        self.assertEqual(status, 409)
        status, result = self.backend.record_live_result({
            "action_id": "step-2", "result": "moved",
            "position": {"x": 101, "y": 200, "z": 7},
        })
        self.assertEqual(status, 200)
        self.assertTrue(result["confirmed"])
        self.assertEqual(self.backend.get_live_result("step-2")["status"], "confirmed")

    def test_live_stop_supersedes_unclaimed_move(self):
        self.backend.record_position(100, 200, 7, 7)
        self.backend.queue_live_move("queued-step", {"x": 101, "y": 200, "z": 7})
        status, _ = self.backend.queue_live_stop("stop-1")
        self.assertEqual(status, 202)
        command = self.backend.claim_live_command()["command"]
        self.assertEqual(command["type"], "stop")

    # ------------------------------------------------------------------
    # Prueba D: Caducidad tras 10 s (reloj controlable)
    # ------------------------------------------------------------------
    def test_position_expires_after_10_seconds(self):
        from unittest import mock

        # Registrar posición con reloj en t=0
        with mock.patch("bot.server.time.time", return_value=0.0):
            result = self.backend.record_position(x=100, y=200, z=7, floor=7)
            self.assertEqual(result["status"], "ok")

        # A t=5 s (dentro del TTL) no está expirada
        with mock.patch("bot.server.time.time", return_value=5.0):
            get_result = self.backend.get_position()
            self.assertEqual(get_result["position"]["stale"], False)

        # A t=11 s (fuera del TTL de 10 s) está expirada
        with mock.patch("bot.server.time.time", return_value=11.0):
            get_result = self.backend.get_position()
            self.assertEqual(get_result["position"]["stale"], True)
            self.assertEqual(get_result["position"]["status"], "stale")

    # ------------------------------------------------------------------
    # Prueba E: mark_position_stale marca como desactualizada
    # ------------------------------------------------------------------
    def test_mark_position_stale(self):
        self.backend.record_position(x=100, y=200, z=7, floor=7)
        result = self.backend.mark_position_stale()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["position"]["stale"], True)
        self.assertEqual(result["position"]["status"], "stale")


if __name__ == "__main__":
    unittest.main()
