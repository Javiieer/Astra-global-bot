import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from bot import world_memory as memory
from bot.world_routes import Navigator

SHA = "a"*64
RUN = "b"*32
A,B = "10,10,7","11,10,7"


def observed(a,b,n):
    return dict(event="EDGE_OBSERVED",position=b,to=b,count=n,**{"from":a})


class ExperienceTests(unittest.TestCase):
    def setUp(self):
        self.db = memory.open_memory(":memory:")
        self.addCleanup(self.db.close)
        self.session = dict(map=SHA,run=RUN,scout="QA")
        self.events = [dict(event="START",position=A),observed(A,B,1)]

    def test_idempotent_and_scoped(self):
        for _ in range(2):
            memory.capture(self.db,self.session,self.events)
        self.assertEqual(memory.summary(self.db,SHA)["outcomes"],{"observed":1})
        self.assertEqual(memory.hints(self.db,SHA),{((10,10,7),(11,10,7))})
        self.assertFalse(memory.hints(self.db,"f"*64))
        with self.assertRaises(ValueError):
            memory.capture(self.db,dict(self.session,map="f"*64),self.events)

    def test_mismatch_and_timeout(self):
        self.events[1]["position"] = A
        self.events.append(dict(event="EDGE_BLOCKED",position=A,to=B,
                                reason="no_position_confirmation",**{"from":A}))
        memory.capture(self.db,self.session,self.events)
        self.assertEqual(memory.summary(self.db,SHA)["outcomes"],{"unverified":2})
        self.assertFalse(memory.hints(self.db,SHA))

    def test_repetition(self):
        for n in range(2,11):
            self.events.append(observed(B,A,n) if n%2==0 else observed(A,B,n))
        memory.capture(self.db,self.session,self.events)
        self.assertEqual(memory.oscillations(self.db,SHA),{(A,B):10})
        self.assertFalse(memory.hints(self.db,SHA))
        self.assertEqual(memory.summary(self.db,SHA)["distinct_observed"],2)

    def test_log_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root/"log.txt"
            log.write_text("")
            path = root/"session.json"
            path.write_text(json.dumps(dict(self.session,log=str(log))))
            source = sqlite3.connect(root/"scout-global-evidence.sqlite")
            source.execute("CREATE TABLE observations(run,seq,body)")
            source.executemany("INSERT INTO observations VALUES(?,?,?)",
                               [(RUN,i,json.dumps(e)) for i,e in enumerate(self.events)])
            source.commit()
            source.close()
            with self.assertRaises(ValueError):
                memory.import_session(self.db,path)
            self.assertFalse(memory.hints(self.db,SHA))

    def test_tie_preference_and_separation(self):
        a,b,c,d = (10,10,7),(11,10,7),(10,11,7),(11,11,7)
        tiles = {p:dict(terrain="ground",house=None,ids=[100],attributes=[],incomplete=False)
                 for p in (a,b,c,d)}
        nav = Navigator(tiles.get,{})
        self.assertEqual(nav.plan(a,d)["steps"][0]["enter"],c)
        memory.capture(self.db,self.session,self.events)
        nav.observed = memory.hints(self.db,SHA)
        leg = nav.plan(a,d)
        self.assertEqual(leg["steps"][0]["enter"],b)
        self.assertEqual(leg["observations"],"NOT_RUN")
        doc = dict(mode="PLAN_ONLY",sources={memory.MAP:SHA},legs=[leg],profile={})
        for _ in range(2):
            memory.save_plan(self.db,doc)
        summary = memory.summary(self.db,SHA)
        self.assertEqual((summary["predicted_steps"],summary["distinct_observed"]),(2,1))
        nav.avoid.add(b)
        self.assertEqual(nav.plan(a,d)["steps"][0]["enter"],c)
        leg["count"]=5
        with self.assertRaises(ValueError):
            memory.save_plan(self.db,doc)
