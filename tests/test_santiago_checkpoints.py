import unittest
from bot.santiago_checkpoints import verified_steps

RUN = "ab" * 16


def checkpoint(seq, value, prev, run=RUN):
    return f"QUESTQA Rook Tutorial Scout QUEST_CHECKPOINT {run}_{seq} journal={value} previous={prev}"


class SantiagoCheckpointTests(unittest.TestCase):
    def test_chat_is_not_progress(self):
        self.assertEqual(verified_steps({"Run": RUN}, ["Santiago: Quest Log"]), [])

    def test_prefix_only_unlocks_first_segment(self):
        rows = [checkpoint(1, 0, "nil"), checkpoint(2, 1, 0), checkpoint(3, 1, 1)]
        self.assertEqual(len(verified_steps({"Run": RUN}, rows)), 1)
        self.assertEqual(len(verified_steps({"Run": RUN}, rows + [checkpoint(4, 2, 1)])), 2)

    def test_rejects_stale_cross_run_or_skipped_step(self):
        old = checkpoint(2, 1, 0, "cd" * 16)
        self.assertEqual(verified_steps({"Run": RUN}, [checkpoint(1, 0, "nil"), old]), [])
        with self.assertRaises(ValueError):
            verified_steps({"Run": RUN}, [checkpoint(1, 0, "nil"), checkpoint(4, 2, 1)])


    def test_only_a_trusted_mismatch_can_report_failed_segment(self):
        from bot.quest_evidence import check_transition
        after = checkpoint(2, 0, 0).replace("QUEST_CHECKPOINT", "QUEST_REJECTED")
        steps = verified_steps({"Run": RUN}, [checkpoint(1, 0, "nil"), after])
        self.assertEqual(len(steps), 1)
        self.assertEqual(check_transition(**steps[0]), "NO_CHANGE")
        with self.assertRaises(ValueError):
            verified_steps({"Run": RUN}, [checkpoint(1, 0, "nil"), after, checkpoint(3, 1, 0)])