import json
import tempfile
import unittest
from pathlib import Path

from bot.rook_test_report import END, START, movement_case


class RookTestReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def write(self, ident, **changes):
        data = dict(mode="LIVE_PILOT", id=ident, action="walk_north", character="TestQA",
                    status="CONFIRMED", recorded_at=1, client_status="moved")
        data.update({"from": START, "expected": END, "observed": END})
        data.update(changes)
        (self.folder / f"rook-step-{ident}.json").write_text(json.dumps(data), encoding="utf-8")

    def test_separates_simulation_and_wrong_coordinates(self):
        self.write("a"*24, mode="SIMULATED")
        self.write("b"*24, observed=START)
        self.assertEqual(movement_case(self.folder), {"case":"single_step", "result":"NOT_RUN", "ignored":2})

    def test_pass_requires_receipt_and_destination(self):
        self.write("a"*24)
        self.assertEqual(movement_case(self.folder)["result"], "PASS")

    def test_newer_blocked_run_is_not_hidden_by_old_pass(self):
        self.write("a"*24)
        self.write("b"*24, recorded_at=2, status="NO_RECEIPT")
        report = movement_case(self.folder)
        self.assertEqual((report["result"], report["runner_status"]), ("BLOCKED", "NO_RECEIPT"))
