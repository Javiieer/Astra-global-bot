"""Phase 4 tests use synthetic inventories only."""
import unittest
from dataclasses import replace

from bot.survival import State, Survival, OFFERS
from bot.survival_lab import escape
from bot.world_routes import Navigator


class SurvivalTests(unittest.TestCase):
    def setUp(self):
        self.s = State("Rookgaard",150,150,gold=69,reserve=20,
                       capacity=2030,slots=5)
        self.prices = {(shop,item):limit for item,(shop,limit) in OFFERS.items()}
        self.weights = {7876:265,3600:500,266:270,268:270,7643:310,3577:1300}
        self.brain = Survival()

    def tick(self,trade=None,**changes):
        return self.brain.tick(replace(self.s,**changes),self.prices,self.weights,trade=trade)

    def test_heal_then_mana_then_meal(self):
        self.s = State("Thais",75,200,0,100,stock={266:2,268:2,3577:3},hungry=True)
        self.assertEqual(self.tick()["action"],"heal")
        self.assertEqual(self.tick(now=100)["action"],"wait")
        self.s.hp=200
        self.s.stock[266]-=1
        self.assertEqual(self.tick(now=200)["action"],"receipt")
        self.assertEqual(self.tick(now=300)["reason"],"cooldown")
        self.assertEqual(self.tick(now=1650)["action"],"mana")
        self.s.stock[268]-=1
        self.s.mp=90
        self.assertEqual(self.tick(now=1700)["action"],"receipt")
        self.assertEqual(self.tick(now=3300)["action"],"eat")
        self.s.stock[3577]-=1
        self.assertEqual(self.tick(now=3500)["action"],"receipt")
        self.assertEqual(self.tick(now=5500)["action"],"resume")

    def test_no_retry_on_masked_heal(self):
        self.s.hp=70
        self.assertEqual(self.tick(stock={7876:1})["item"],7876)
        self.assertEqual(self.tick(now=2300)["reason"],"unverified_heal")
        self.assertEqual(self.tick(stock={7876:5},now=8000)["action"],"retreat")

    def test_tutorial_items(self):
        self.assertEqual(self.tick(stock={3578:3,3577:1},hungry=True)["action"],"restock")
        self.assertEqual(self.tick(stock={3600:1},protected={3600:1},hungry=True)["action"],"restock")

    def test_knight_gate(self):
        for voc,level,wanted in ((4,129,266),(4,130,7643),(8,130,7643),(1,130,266)):
            self.brain=Survival()
            self.assertEqual(self.tick(town="Thais",hp=60,vocation=voc,level=level,
                                       stock={7643:1,266:1})["item"],wanted)

    def test_capacity_reserve_and_slots(self):
        self.assertEqual(self.tick()["cost"],49)
        for args,reason in [({"slots":4},"inventory_space"),({"capacity":2029},"inventory_space"),
                            ({"gold":68},"quest_funds"),({"visible":False},"inventory_hidden")]:
            self.assertEqual(self.tick(**args)["reason"],reason)

    def test_bad_offer_or_wrong_shop(self):
        self.assertEqual(self.tick("Norma")["reason"],"wrong_vendor")
        self.prices["Lily",7876]=21
        self.assertEqual(self.tick("Lily")["reason"],"offer_unverified")
        del self.prices["Lily",7876]
        self.assertEqual(self.tick("Lily")["reason"],"offer_unverified")

    def test_ambiguous_purchase_frozen(self):
        self.assertEqual(self.tick("Lily")["action"],"buy")
        self.assertEqual(self.tick("Lily",gold=29,now=1000)["action"],"wait")
        self.assertEqual(self.tick("Lily",gold=29,now=2300)["reason"],"unverified_buy")
        self.assertEqual(self.tick("Lily",now=6000)["action"],"hold")

    def test_receipt_and_next_vendor(self):
        self.tick("Lily")
        self.s.gold-=40
        self.s.stock[7876]=2
        self.assertEqual(self.tick(now=800)["action"],"receipt")
        self.assertEqual(self.tick("Norma",now=1600)["cost"],9)

    def test_combat_limits(self):
        self.s.threats=("rat",)
        self.s.blocker="rat"
        self.assertEqual(self.tick()["action"],"attack")
        self.assertEqual(self.tick(fighting=True)["action"],"monitor")
        for args in (dict(damage=8),dict(combat_ms=8000),dict(threats=("rat","rat")),
                     dict(threats=("orc",)),dict(blocker=None),dict(hp=120)):
            self.assertEqual(self.tick(**args)["action"],"retreat")
        self.assertEqual(self.tick(hp=80,stock={7876:1})["action"],"heal")

    def test_no_trade_in_danger(self):
        self.assertEqual(self.tick("Lily",pz_locked=True)["action"],"wait")
        self.assertEqual(self.tick("Lily",hp=0)["action"],"hold")
        self.assertEqual(self.tick("Lily",hp=100)["action"],"hold")
        self.assertEqual(self.tick("Lily",hp=40)["action"],"retreat")

    def test_escape_is_local(self):
        a,b,c=(1,1,7),(2,1,7),(3,1,7)
        tiles={p:dict(terrain="ground",house=None,ids=[100],attributes=[],incomplete=False)
               for p in (a,b,c)}
        nav=Navigator(tiles.get,{})
        self.assertEqual(escape(nav,a,c,[b])["status"],"unverified")
        self.assertEqual(nav.avoid,set())
        self.assertEqual(escape(nav,b,a,[c])["arrival"],a)

    def test_knight_affordable_fallback(self):
        plan=self.tick(town="Thais",vocation=4,level=130,gold=135,capacity=5000)
        self.assertEqual(plan["orders"][0]["item"],266)
        self.assertEqual(plan["cost"],115)

    def test_trade_spacing_and_damage(self):
        self.tick("Lily")
        self.s.stock[7876]=2
        self.s.gold-=40
        self.assertEqual(self.tick(now=100)["action"],"receipt")
        self.assertEqual(self.tick("Norma",now=200)["reason"],"trade_cooldown")
        self.assertEqual(self.tick("Norma",now=750)["action"],"buy")
        self.assertEqual(self.tick(hp=25,now=800)["action"],"retreat")
