import unittest
from bot.quest_qa_report import render, verdict


class QuestQaReportTest(unittest.TestCase):
    def test_tib_version_and_full_game_are_independent(self):
        for status in ("PILOT_VERIFIED", "BLOCKED", "IN_PROGRESS", "PENDING_LIVE"):
            self.assertEqual(verdict(status, True), "gray")
        self.assertEqual(verdict("COMPLETE", False), "gray")
        self.assertEqual(verdict("COMPLETE", True), "green")
        self.assertEqual(verdict("FAILED", False), "red")

    def test_failure_report_has_reproduction_and_evidence(self):
        q = dict(id="example_v1", name="Example | Quest", status="FAILED",
                 wiki_verified=False, detail="Expected 2, observed 1", scope_sha256="ab" * 32)
        md = render(dict(quests=[q], discovery=[]), "2026-12-10")
        self.assertIn("🔴 Falló", md)
        self.assertIn("Expected 2, observed 1", md)
        self.assertIn("example_v1", md)
        self.assertIn("Example \\| Quest", md)
