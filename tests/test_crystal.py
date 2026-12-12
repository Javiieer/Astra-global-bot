import unittest

from bot.blood_crystal import storage
from bot.crystal_report import CASES, evaluate


class CrystalTests(unittest.TestCase):
    def setUp(self):
        self.report = dict(Status="PASS", Expected=6, Cases=[])
        self.steps, self.saved = [], []
        for i, (task, state, labels) in enumerate(CASES, 1):
            name = f"Lab Soul aabbcc1122 {i}"
            self.report["Cases"].append(dict(name=name, index=i, task=task, status="PASS"))
            self.saved.append(f"{i}:{state}")
            for j, label in enumerate(labels + ["wait for safe logout"], 1):
                self.steps.append(dict(character=name, case=i, task=task, step=j, label=label, status="PASS"))

    def status(self):
        return evaluate(self.report, self.steps, self.saved)["status"]

    def test_keys(self):
        self.assertEqual(storage("Mission05"), 704494253)
        self.assertEqual(storage("QuestLine"), 1420047326)

    def test_complete(self):
        self.assertEqual(self.status(), "PASS")

    def test_unchanged_crystal(self):
        self.saved[2] = "3:2:1:0"
        self.assertEqual(self.status(), "UNVERIFIED")

    def test_missing_step(self):
        self.steps.pop()
        self.assertEqual(self.status(), "UNVERIFIED")

    def test_wrong_player(self):
        self.steps[0]["character"] = "Rook Tutorial Scout"
        self.assertEqual(self.status(), "UNVERIFIED")

    def test_partial_login(self):
        self.report["Cases"].pop()
        self.assertEqual(self.status(), "UNVERIFIED")
