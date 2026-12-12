import unittest
import json
from pathlib import Path

from bot.astra_interface import ActionMode, ActionStatus, LiveAdapter, Position, SimulatedAdapter
from bot.player_engine import PlayerEngine

FIXTURE = json.loads((Path(__file__).resolve().parent.parent / "bot/fixtures/rookgaard_v1.json").read_text(encoding="utf-8"))


class StubLiveAdapter(LiveAdapter):
    def __init__(self, response=None):
        super().__init__(action_timeout=0.01, poll_interval=0)
        self.sample = response or {
            "status": "ok",
            "position": {
                "x": 100, "y": 200, "z": 7, "stale": False,
                "character": "TestQA", "client_version": 860,
                "world_host": "127.0.0.1:7171:860", "updated_at": 1,
                "player_stats": {"health": 82, "max_health": 100, "mana": 45,
                                  "max_mana": 60, "soul": 100, "level": 8,
                                  "free_capacity": 34.5},
                "creatures": [{"id": "44", "name": "Rat", "x": 101, "y": 200,
                               "z": 7, "is_npc": False, "is_player": False,
                               "is_monster": True, "health_percent": 100}],
            },
        }
        self.calls = []
        self.receipts = {}

    def _request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        if path == "/position":
            return self.sample
        if path == "/live/move":
            target = payload["target"]
            self.sample["position"].update(target)
            self.receipts[payload["action_id"]] = {
                "status": "confirmed", "confirmed": True,
                "result": "moved", "position": target,
            }
            return {"status": "queued"}
        if path == "/live/stop":
            self.sample["position"].update({"x": 100, "y": 200, "z": 7})
            self.receipts[payload["action_id"]] = {
                "status": "confirmed", "confirmed": True,
                "result": "stopped", "position": {"x": 100, "y": 200, "z": 7},
            }
            return {"status": "queued"}
        if path.startswith("/live/result?"):
            action_id = path.split("=", 1)[1]
            return self.receipts.get(action_id, {"status": "pending"})
        return {"error": "unexpected_request"}


class LiveAdapterTests(unittest.TestCase):
    def test_observe_requires_fresh_860_testqa_loopback(self):
        adapter = StubLiveAdapter()
        observation = adapter.observe()
        self.assertEqual(observation.mode, ActionMode.LIVE)
        self.assertEqual(observation.position, Position(100, 200, 7))
        self.assertEqual(observation.player_stats["health"], 82)
        self.assertEqual(observation.visible_creatures[0]["name"], "Rat")
        self.assertTrue(adapter.is_reachable())

        adapter.sample["position"]["stale"] = True
        with self.assertRaises(ConnectionError):
            adapter.observe()
        self.assertFalse(adapter.is_reachable())

    def test_move_is_adjacent_only_and_confirms_client_receipt(self):
        adapter = StubLiveAdapter()
        rejected = adapter.move(Position(103, 200, 7), "skip-step")
        self.assertFalse(rejected.confirmed)
        self.assertEqual(rejected.status, ActionStatus.FAILED)
        self.assertFalse(any(path == "/live/move" for _, path, _ in adapter.calls))

        result = adapter.move(Position(101, 200, 7), "step-1")
        self.assertTrue(result.confirmed)
        self.assertEqual(result.status, ActionStatus.CONFIRMED)
        self.assertEqual(result.position_after, Position(101, 200, 7))
        self.assertEqual(result.mode, ActionMode.LIVE)

    def test_unsupported_npc_action_fails_closed_and_stop_requires_receipt(self):
        adapter = StubLiveAdapter()
        adapter.observe()
        interaction = adapter.interact("norma", "talk-1")
        self.assertFalse(interaction.confirmed)
        self.assertEqual(interaction.status, ActionStatus.FAILED)

        stopped = adapter.stop()
        self.assertTrue(stopped.confirmed)
        self.assertEqual(stopped.status, ActionStatus.CONFIRMED)
        self.assertFalse(adapter.is_reachable())

    def test_combat_brain_uses_hp_percentage_for_heal_or_flee_decisions(self):
        adapter = SimulatedAdapter(FIXTURE)
        engine = PlayerEngine(adapter, session_id="combat-observation", mode=ActionMode.LIVE)
        observation = adapter.observe()
        rat = {"id": "rat-1", "name": "Rat", "x": 1, "y": 0, "z": 0}

        observation.player_stats = {"health": 25, "max_health": 100}
        heal = engine._decide_combat_action(rat, observation)
        self.assertEqual(heal["type"], "heal")

        observation.player_stats = {"health": 45, "max_health": 100}
        flee = engine._decide_combat_action(rat, observation)
        self.assertEqual(flee["type"], "flee")


if __name__ == "__main__":
    unittest.main()
