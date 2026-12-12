import unittest
from pathlib import Path
from unittest.mock import patch

from bot import workbench as wb


class WorkbenchTests(unittest.TestCase):
    def state(self, specs):
        return {"free": 2400, "listeners": [
            {"port": port, "bind": "127.0.0.1", "pid": pid, "exe": str(exe), "argv": [str(exe), *args]}
            for pid, (_, ports, exe, _, args) in enumerate(specs, 10) for port in ports
        ]}

    def test_healthy_stack_is_reused(self):
        specs = wb.components()
        state = self.state(specs)
        def never_spawn(*args, **kwargs):
            self.fail("An active component must not be duplicated")
        with patch.object(wb, "validate_inputs"):
            result = wb._ensure_stack(lambda: state, never_spawn, lambda _: None)
        self.assertIn("TFS: ACTIVO", result)
        self.assertIn("Panel: ACTIVO", result)

    def test_wildcard_binding_and_wrong_database_flags_are_rejected(self):
        spec = wb.components()[0]
        state = self.state([spec])
        state["listeners"][0]["bind"] = "0.0.0.0"
        self.assertEqual(wb.classify_ports(state, spec), "CONFLICTO")
        state["listeners"][0]["bind"] = "127.0.0.1"
        state["listeners"][0]["argv"][-1] = "--defaults-file=another.ini"
        self.assertEqual(wb.classify_ports(state, spec), "CONFLICTO")

    def test_missing_service_is_not_started_under_ram_floor(self):
        specs = wb.components()
        state = self.state(specs[:-1])
        self.assertEqual(wb.MIN_FREE_RAM_MIB, 500)
        state["free"] = wb.MIN_FREE_RAM_MIB - 1
        def never_spawn(*args, **kwargs):
            self.fail("Preflight must stop before spawning")
        with patch.object(wb, "validate_inputs"), self.assertRaisesRegex(RuntimeError, "RAM libre"):
            wb._ensure_stack(lambda: state, never_spawn, lambda _: None)

    def test_both_game_ports_belong_to_same_process(self):
        spec = wb.components()[1]
        state = self.state([spec])
        state["listeners"][1]["pid"] += 1
        self.assertEqual(wb.classify_ports(state, spec), "CONFLICTO")

