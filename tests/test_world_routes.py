"""No client, network or QA database required."""
import unittest
from bot.world_routes import Navigator


def tile(kind="ground", ids=(100,), attrs=(), flags=(), house=None):
    return dict(terrain=kind,ids=ids,attributes=attrs,flags=flags,house=house,incomplete=False)


class Routes(unittest.TestCase):
    def setUp(self):
        self.a,self.b,self.c = (15,10,7),(16,10,7),(17,10,7)
        self.tiles = {p:tile() for p in (self.a,self.b,self.c)}
        self.doors = {1631:("Key","locked"),1632:("Key","closed"),
                      1646:("Level","closed"),1642:("Quest","closed")}

    def nav(self,**opts):
        return Navigator(self.tiles.get,self.doors,**opts)

    def test_budget_not_wall(self):
        q = self.nav().plan(self.a,self.c,1)
        self.assertEqual((q["status"],q["reason"]),("unverified","budget_exhausted"))
        del self.tiles[self.b]
        q = self.nav().plan(self.a,self.c)
        self.assertGreater(q["frontier"]["not_indexed"],0)
        self.assertEqual(q["status"],"unverified")

    def test_avoid_and_replan(self):
        self.tiles.update({(x,11,7):tile() for x in (15,16,17)})
        q = self.nav(avoid=[self.b]).plan(self.a,self.c)
        self.assertEqual(len(q["steps"]),4)
        self.assertNotIn(self.b,[s["enter"] for s in q["steps"]])

    def test_level_key_and_storage(self):
        for item,aid,valid,invalid in [(1631,6010,dict(keys=[6010]),dict(keys=[6011])),
                                       (1646,1100,dict(level=100),dict(level=99)),
                                       (1642,3011,None,dict(level=999)),
                                       (1632,1001,None,{}),(1646,1001,None,{}),(1646,1020,None,dict(level=100))]:
            self.tiles[self.b] = tile("door",[100,item],[(1,"04"+aid.to_bytes(2,"little").hex())])
            self.assertEqual(self.nav(**invalid).plan(self.a,self.c)["status"],"unverified")
            if valid:
                self.assertEqual(self.nav(**valid).plan(self.a,self.c)["status"],"candidate")

    def test_teleport_one_way(self):
        self.tiles[self.b] = tile("teleport",[1949],[(0,"0811000a0007")])
        self.assertEqual(self.nav().plan(self.a,self.c)["steps"][0]["action"],"teleport")
        self.assertEqual(self.nav().plan(self.c,self.a)["status"],"unverified")
        self.tiles[self.b] = tile("teleport",[1949],[(0,"080000000000")])
        self.assertIn("portal_destination_missing",self.nav().plan(self.a,self.c)["frontier"])

    def test_rope_and_ladder(self):
        goal = (16,11,6)
        self.tiles[goal] = tile()
        self.tiles[self.b] = tile(ids=[386])
        self.assertEqual(self.nav().plan(self.a,goal)["status"],"unverified")
        self.assertEqual(self.nav(rope=True).plan(self.a,goal)["steps"][0]["action"],"use_rope")
        self.tiles[self.b] = tile(ids=[100,1948])
        self.assertEqual(self.nav().plan(self.b,goal)["steps"][0]["action"],"use_up")
        self.assertEqual(len(self.nav().plan(self.a,self.c)["steps"]),2)

    def test_floor_and_house(self):
        goal = (16,9,6)
        self.tiles[goal] = tile()
        self.tiles[self.b] = tile("floor_change",flags=["north"])
        self.assertEqual(self.nav().plan(self.a,goal)["arrival"],goal)
        self.tiles[goal] = tile(house=10)
        self.assertEqual(self.nav().plan(self.a,goal)["status"],"unverified")
        self.tiles[self.b] = tile("door",[1632],house=10)
        self.assertEqual(self.nav().plan(self.a,self.c)["status"],"unverified")

    def test_unknown_script(self):
        self.tiles[self.b] = tile(attrs=[(0,"05e903")])
        self.assertIn("unreviewed_attributes",self.nav().plan(self.a,self.c)["frontier"])
