import unittest

from bot.quest_evidence import check_transition, santiago_quest


class SantiagoEvidenceTest(unittest.TestCase):
    def setUp(self):
        contract = santiago_quest()["lab_contract"]
        self.base = {k: contract[k] for k in (
            "world_sha256", "spawn_xml_sha256", "npc_lua_sha256", "quest_kv"
        )} | {"source": "TEST", "session_id": "fresh-a", "character_id": "qa-1",
              "client_version": "8.60", "chest_50080_claimed": False}
        self.init = "first_journal_advance_0_to_1"
        self.assign = "first_assignment_confirmed_1_to_2"

    def snap(self, seq, journal, **extra):
        return self.base | {"seq": seq, "journal": journal} | extra

    def test_hello_starts_journal(self):
        self.assertEqual(check_transition(self.init, self.snap(1, 0), self.snap(2, 1)),
                         "TEST_CONFIRMED")

    def test_first_yes_is_not_completion_second_is(self):
        self.assertEqual(check_transition(self.assign, self.snap(2, 1), self.snap(3, 1)), "NO_CHANGE")
        self.assertEqual(check_transition(self.assign, self.snap(3, 1), self.snap(4, 2)),
                         "TEST_CONFIRMED")

    def test_modal_does_not_substitute_for_journal(self):
        self.assertEqual(check_transition(self.init, self.snap(1, 0),
                         self.snap(2, None, dialogue_open=True)), "BLOCKED")

    def test_stale_and_mismatched_scope_rejected(self):
        for after in (self.snap(1, 1), self.snap(2, 1, session_id="other"),
                      self.snap(2, 1, npc_lua_sha256="different"),
                      self.snap(2, 1, world_sha256="different"),
                      self.snap(2, 1, spawn_xml_sha256="different"),
                      self.snap(2, 1, client_version="8.70"),
                      self.snap(2, 1, character_id="other"),
                      self.snap(2, 1, source="LAB_QUEST_KV")):
            with self.subTest(after=after):
                self.assertEqual(check_transition(self.init, self.snap(1, 0), after), "BLOCKED")

    def test_old_character_shortcut_and_boolean_rejected(self):
        self.assertEqual(check_transition(self.init, self.snap(1, 1), self.snap(2, 1)), "BLOCKED")
        self.assertEqual(check_transition(self.init, self.snap(1, 0),
                         self.snap(2, 3, chest_50080_claimed=True)), "BLOCKED")
        self.assertEqual(check_transition(self.init, self.snap(1, 0), self.snap(2, True)), "BLOCKED")

    def test_skipping_stage_is_not_success(self):
        self.assertEqual(check_transition(self.init, self.snap(1, 0), self.snap(2, 2)),
                         "UNEXPECTED_TRANSITION")
