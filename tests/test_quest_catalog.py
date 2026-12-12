import copy
from http.server import HTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from bot.quest_catalog import CatalogError, ROOT, load_catalog, public_catalog
from bot.quest_inventory import build_inventory
from bot.quest_runs import summarize_quest
from bot.server import BotHandler


class QuestCatalogTest(unittest.TestCase):
    def test_checked_in_santiago(self):
        q = next(q for q in public_catalog()["quests"] if q["id"] == "the_beginning_v1")
        self.assertEqual(q["start_position"], {"x": 32032, "y": 32273, "z": 6})
        self.assertEqual([(m["before"], m["after"]) for m in q["milestones"]], [(0, 1), (1, 2)])

    def test_invalid_versions_duplicates_and_positions(self):
        sample = json.loads((ROOT / "rookgaard/v1/index.json").read_text(encoding="utf-8"))
        for mode in ("version", "duplicate", "position"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / "rookgaard/v1/index.json"
                path.parent.mkdir(parents=True)
                data = copy.deepcopy(sample)
                q = data["quests"][0]
                if mode == "version":
                    q["client_version"] = "8.70"
                elif mode == "duplicate":
                    data["quests"].append(q)
                else:
                    q["start_position"]["z"] = True
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(CatalogError):
                    load_catalog(root)

    def test_inventory_keeps_reference_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "XML").mkdir()
            (d / "npc").mkdir()
            (d / "XML/quests.xml").write_text(
                '<quests><quest name="Example Quest I"/><quest name="A quest"><mission name="A mission"/></quest></quests>')
            (d / "npc/a.lua").write_text('local x = player:questKV("the-beginning")')
            scan = build_inventory(d, [{"title": "The Beginning Quest", "articleId": 25540},
                                       {"title": "Modern-only Quest", "articleId": 1}])
            self.assertEqual(scan["excluded_examples"], ["Example Quest I"])
            self.assertEqual(scan["candidates"][0]["missions"], ["A mission"])
            self.assertEqual(scan["candidates"][1]["wiki_reference_ids"], [25540])
            self.assertNotIn("Modern-only", str(scan))

    def test_http_read_only_and_invalid_returns_503(self):
        with HTTPServer(("127.0.0.1", 0), BotHandler) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/api/bot/quests"
                with urlopen(url, timeout=3) as response:
                    self.assertEqual(json.load(response)["mode"], "READ_ONLY")
                with self.assertRaises(HTTPError) as post:
                    urlopen(Request(url, data=b"", method="POST"), timeout=3)
                self.assertEqual(post.exception.code, 405)
                post.exception.close()
                with patch("bot.server.public_catalog", side_effect=CatalogError("invalid")):
                    with self.assertRaises(HTTPError) as bad:
                        urlopen(url, timeout=3)
                    self.assertEqual(bad.exception.code, 503)
                    bad.exception.close()
            finally:
                server.shutdown()
                worker.join()

    def test_status_evidence_pilot_not_complete(self):
        q = load_catalog()["the_beginning_v1"]
        c = q["lab_contract"]
        base = {k:c[k] for k in ("world_sha256","spawn_xml_sha256","npc_lua_sha256","quest_kv")} | {
            "source": "LAB_QUEST_KV", "client_version": "8.60", "session_id": "s",
            "character_id": "p", "chest_50080_claimed": False}
        def snap(seq, journal):
            return base | {"seq": seq, "journal": journal}
        first, second = q["completion_criteria"]
        a, b = {"milestone":first,"before":snap(1,0),"after":snap(2,1)}, {
            "milestone":second,"before":snap(2,1),"after":snap(3,2)}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / (q["id"]+".json")
            self.assertEqual(summarize_quest(q,d)["status"], "PENDING_LIVE")
            def put(steps,source="LAB_QUEST_KV"):
                path.write_text(json.dumps({"source":source,"quest_id":q["id"],"steps":steps}), encoding="utf-8")
                return summarize_quest(q,d)
            self.assertEqual(put([a,b],"TEST")["status"], "PENDING_LIVE")
            self.assertEqual(put([a])["status"], "IN_PROGRESS")
            self.assertEqual(put([a,b])["status"], "PILOT_VERIFIED")
            q["lab_contract"]["coverage"] = "full_quest"
            self.assertEqual(put([a,b])["status"], "COMPLETE")
            q["lab_contract"]["coverage"] = "pilot"
            wrong = put([a,b | {"after":snap(3,1)}])
            self.assertEqual(wrong["status"], "FAILED")
            self.assertIn(second,wrong["detail"])
            self.assertEqual(put([a,{"milestone":second}])["status"], "BLOCKED")

