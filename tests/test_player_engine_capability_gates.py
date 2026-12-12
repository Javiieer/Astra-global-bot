import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bot.astra_interface import ActionMode, Position, SimulatedAdapter
from bot.player_engine import PlayerEngine, PlayerState

def make_engine(engine_type=PlayerEngine):
    fixture = json.loads((ROOT / "bot/fixtures/rookgaard_v1.json").read_text(encoding="utf-8"))
    adapter = SimulatedAdapter(fixture)
    engine = engine_type(
        adapter=adapter,
        session_id="capability-gate-test",
        start_x=0,
        start_y=0,
        start_z=0,
        target_npc_id="npc_1",
        max_steps=50,
        mode=ActionMode.SIMULATED,
    )
    return engine, adapter


class ForcedHealEngine(PlayerEngine):
    def _decide_next_action(self, obs):
        return {"type": "heal", "creature_name": "Rat"}


class DisconnectedAdapter(SimulatedAdapter):
    def observe(self):
        raise ConnectionError("heartbeat caducado")


class PlayerEngineCapabilityGateTests(unittest.TestCase):
    def test_path_around_wall_uses_only_confirmed_tiles(self):
        fixture = json.loads((ROOT / "bot/fixtures/rookgaard_v1.json").read_text(encoding="utf-8"))
        fixture["fixture"]["blocked_tiles"] = [{"x": 4, "y": y} for y in range(9)]
        adapter = SimulatedAdapter(fixture)
        adapter.set_start_position(0, 5, 0)
        engine = PlayerEngine(
            adapter=adapter,
            session_id="wall-route-test",
            start_x=0,
            start_y=5,
            start_z=0,
            target_npc_id="npc_1",
            max_steps=50,
            mode=ActionMode.SIMULATED,
        )

        decision = engine._plan_move_to(Position(0, 5, 0), Position(8, 5, 0), adapter.observe())

        self.assertEqual(decision["type"], "move")
        self.assertNotEqual((decision["target"].x, decision["target"].y), (4, 5))
        self.assertLessEqual(abs(decision["target"].x - 0), 1)
        self.assertLessEqual(abs(decision["target"].y - 5), 1)
        state = engine.run()
        blocked = {(tile["x"], tile["y"]) for tile in fixture["fixture"]["blocked_tiles"]}
        self.assertEqual(state.state, PlayerState.SUCCESS)
        self.assertTrue(all((pos.x, pos.y) not in blocked for pos in state.path_taken))

    def test_diagonal_adjacency_reaches_interaction_state(self):
        engine, _ = make_engine()
        state = engine.run()

        self.assertEqual(state.state, PlayerState.SUCCESS)
        self.assertEqual(state.path_taken[-1], Position(7, 4, 0))

    def test_unimplemented_actions_are_never_reported_as_confirmed(self):
        engine, adapter = make_engine()
        observation = adapter.observe()

        for action in ("combat", "heal", "equip"):
            with self.subTest(action=action):
                result = engine._execute_action({"type": action}, observation)
                self.assertFalse(result["confirmed"])
                self.assertIn("unsupported", result)
                self.assertIsNone(result.get("combat_event"))

    def test_autonomy_stops_once_required_capability_is_missing(self):
        engine, _ = make_engine(ForcedHealEngine)
        state = engine.run()

        self.assertEqual(state.state, PlayerState.BLOCKED)
        self.assertIn("Curación bloqueada", state.stop_reason)
        self.assertEqual(state.confirmed_actions, 0)
        self.assertEqual(state.replans, 0)

    def test_observation_disconnect_becomes_reported_error_not_thread_exception(self):
        fixture = json.loads((ROOT / "bot/fixtures/rookgaard_v1.json").read_text(encoding="utf-8"))
        engine = PlayerEngine(
            adapter=DisconnectedAdapter(fixture), session_id="lost-telemetry-test",
            start_x=0, start_y=0, start_z=0, mode=ActionMode.LIVE,
        )
        state = engine.run()
        self.assertEqual(state.state, PlayerState.ERROR)
        self.assertIn("heartbeat caducado", state.stop_reason)


if __name__ == "__main__":
    unittest.main()
