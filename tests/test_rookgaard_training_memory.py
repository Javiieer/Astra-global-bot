import json
import tempfile
import unittest
from pathlib import Path
from bot.rookgaard_training_memory import ingest,recommend,SERVER_SHA,SCOUT

class TestRookgaardMemory(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name)
        self.db=self.root/"mem.sqlite"
        self.sub=self.root/"reports"
        self.sub.mkdir()
        (self.root/"routes.lua").write_text('local villageRatSpawn = {32114,32212,8}\nlocal villageHuntSpecies = "rat"\n')

    def report(self,n,hp=130,status="PASS",server=SERVER_SHA):
        run=f"{n:032x}"
        p=self.sub/f"{run}.json"
        p.write_text(json.dumps({"Run":run,"Status":status,
            "Server":{"Sha256":server,"Registration":"pinned-lab","Protocol":860},
            "Cases":[{"name":SCOUT,"status":status,"health":hp,"position":"32097,32220,7"}]}))
        p.with_suffix(".log").write_text("\n".join(f"QUESTQA {SCOUT} {l}" for l in (
            "VILLAGE_RAT_SEEN 32113,32214,8","VILLAGE_XP 155 -> 160",
            "VILLAGE_XP 155 -> 160","OK Confirmar regreso al templo con la XP ganada position=32097,32220,7")))
        return p

    def test_deduplication_and_persistence(self):
        p=self.report(1)
        self.assertTrue(ingest(self.db,p))
        self.assertFalse(ingest(self.db,p))
        result=recommend(self.db)[0]
        self.assertEqual((result["runs"],result["last_xp"]),(1,5))
        self.assertFalse(result["repeat_allowed"])

    def test_low_margin_and_failure_revoke_repeat(self):
        for n in (1,2,3):
            ingest(self.db,self.report(n))
        self.assertTrue(recommend(self.db)[0]["repeat_allowed"])
        ingest(self.db,self.report(4,hp=101))
        self.assertEqual(recommend(self.db)[0]["last_result"],"VERIFIED_LOW_MARGIN")
        self.assertFalse(recommend(self.db)[0]["repeat_allowed"])
        ingest(self.db,self.report(5,status="FAIL"))
        self.assertEqual(recommend(self.db)[0]["last_result"],"INCOMPLETE")

    def test_wrong_build_and_world_are_isolated(self):
        with self.assertRaises(ValueError):
            ingest(self.db,self.report(1,server="0"*64))
        ingest(self.db,self.report(2))
        self.assertEqual(recommend(self.db,"other world"),[])

if __name__=="__main__":
    unittest.main()
