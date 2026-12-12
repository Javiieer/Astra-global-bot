"""Offline contracts. Integration tests require only the local static QA files."""
import sqlite3
import unittest
from unittest.mock import patch

from bot import quest_planner as qp
from bot.quest_chests import scan


class QuestTests(unittest.TestCase):
    def test_resolve(self):
        self.assertEqual(qp.resolve("Short Sword Quest"),"short-sword")
        self.assertEqual(qp.resolve("Espada corta"),"short-sword")
        self.assertEqual(qp.resolve("Santiago"),"the-beginning")
        self.assertEqual(qp.resolve("Katana Quest"),"NEEDS_PLAN")
        self.assertEqual(qp.resolve("20 Years a Cook Quest"),"EXCLUDED_POST_860")
        self.assertEqual(qp.resolve("no quest named 9999"),"UNKNOWN_NAME")

    def test_offline_dispatch(self):
        from bot import quest_by_name
        with patch("sys.argv",["bot","--offline","unknown 999"]),patch("subprocess.run") as run:
            with patch("builtins.print"):
                self.assertEqual(quest_by_name.main(),2)
            run.assert_not_called()

    def test_container_contract(self):
        tile = dict(ids=[100,2473],attributes=[[1,"04d0070577fa"]],house=None,incomplete=False)
        chest = dict(pos=[32102,32235,8],children=[3292],nested=[],container=2473)
        lua = ('[64119] = {quest = "combat-knife", item = 3292, position = Position(32102, 32235, 8)}'
               '\naction:uid(uid)\nprogress:get(key)\nprogress:set(key, true)')
        qp.check_chest("combat-knife",chest,tile,lua)
        for record,t,src in [(dict(chest,children=[1]),tile,lua),(chest,dict(tile,attributes=[]),lua),
                             (chest,tile,"--"+lua),(chest,tile,lua.replace("3292","3300")),
                             (chest,dict(tile,house=99),lua)]:
            with self.assertRaises(qp.Pending):
                qp.check_chest("combat-knife",record,t,src)

    def test_duplicate_uid(self):
        def node(k, raw, *children):
            return bytes([254,k])+raw+b"".join(children)+b"\xff"
        chest = node(6,bytes.fromhex("a9090577fa"),node(6,bytes.fromhex("dc0c")))
        def tree(*chests):
            return b"OTBM"+node(0,b"",node(2,b"",node(4,bytes(5),node(5,bytes(2),*chests))))
        self.assertEqual(scan(tree(chest))["64119"]["children"],[3292])
        with self.assertRaises(ValueError):
            scan(tree(chest,chest))


INDEX = qp.memory.ROOT/"world-860.sqlite"


@unittest.skipUnless(INDEX.exists() and qp.world.LAB.exists(),"Local static QA required")
class LabPlans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = sqlite3.connect(INDEX.as_uri()+"?mode=ro",uri=True)
        cls.addClassCleanup(db.close)
        cls.planner = qp.Planner(db)

    def test_all_roundtrips(self):
        for slug in qp.MISSIONS:
            with self.subTest(slug=slug):
                q = self.planner.compile(slug,rope=True)
                self.assertEqual(q["status"],"candidate",q.get("reason"))
                self.assertEqual(q["observations"],"NOT_RUN")
                here = q["start"]
                stages = q["objectives"]
                for stage in stages:
                    if stage["action"]=="travel":
                        leg=stage["route"]
                        self.assertEqual(here,leg["start"])
                        for edge in leg["steps"]:
                            self.assertEqual(edge["origin"],here)
                            here=edge["expected"]
                        self.assertEqual(leg["arrival"],here)
                self.assertEqual(here,(32033,32273,6) if slug=="the-beginning" else q["start"])
                self.assertEqual(sum(s["action"]=="claim_once" for s in stages),1)
                self.assertEqual(sum(s["action"]=="repeat_check" for s in stages),1)
                if slug in qp.TRADES:
                    _,_,take,give,_ = qp.TRADES[slug]
                    exchange, = [s for s in stages if s["action"]=="exchange"]
                    self.assertEqual(exchange["delta"],{take:-1,give:1})
                if slug=="studded-legs":
                    self.assertEqual(sum(e["action"]=="use_rope" for s in stages if "route" in s
                                         for e in s["route"]["steps"]),4)

    def test_guards(self):
        self.assertEqual(self.planner.compile("studded-legs")["reason"],"missing_rope")
        self.assertEqual(self.planner.compile("short-sword",capacity=4799)["reason"],"reward_space")
        self.assertEqual(self.planner.compile("present",slots=1)["reason"],"reward_space")
        self.assertEqual(self.planner.compile("rapier",empty=True,gold=68,reserve=20)["reason"],"quest_funds")
        q=self.planner.compile("short-sword",empty=True,gold=69,reserve=20)
        self.assertEqual(q["status"],"candidate")
        self.assertEqual(q["supplies"]["final_gold"],20)
        self.assertEqual(q["profile"]["stock"],{})
