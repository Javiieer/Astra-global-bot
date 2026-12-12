"""Deterministic offline QA policy. Decisions are data, never Astra commands."""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class State:
    town: str
    hp: int
    max_hp: int
    mp: int = 0
    max_mp: int = 0
    vocation: int = 0
    level: int = 1
    stock: dict = field(default_factory=dict)
    protected: dict = field(default_factory=dict)
    gold: int = 0
    reserve: int = 0
    # Free capacity in hundredths of an ounce; slots are confirmed free slots.
    capacity: int = 0
    slots: int = 0
    visible: bool = True
    hungry: bool = False
    threats: tuple = ()
    blocker: Optional[str] = None
    fighting: bool = False
    pz_locked: bool = False
    damage: int = 0
    combat_ms: int = 0
    now: int = 0

    def available(self, item):
        return max(0,self.stock.get(item,0)-self.protected.get(item,0))

    def health_items(self):
        if self.town=="Rookgaard":
            return (7876,266)
        return (7643,266) if self.vocation in (4,8) and self.level>=130 else (266,)

    def foods(self):
        # Keep fish and meat for the island tutorial.
        return (3600,) if self.town=="Rookgaard" else (3578,3577,3600)


# Reviewed ceilings, not an assumption that a shop is open.
OFFERS = {7876:("Lily",20),3600:("Norma",3),266:("Xodet",50),
          7643:("Xodet",379),268:("Xodet",56),3577:("Frodo",5)}


def restock(s, prices, weights):
    if not s.visible or s.town not in ("Rookgaard","Thais") or s.threats or s.fighting or s.pz_locked:
        return dict(action="hold",reason="unsafe_trade")
    rook = s.town=="Rookgaard"
    needs = []
    if not any(s.available(i) for i in s.health_items()):
        needs.append((s.health_items()[0],2))
    if s.max_mp and not s.available(268):
        if rook:
            return dict(action="hold",reason="mana_vendor_unverified")
        needs.append((268,3))
    if not any(s.available(i) for i in s.foods()):
        needs.append((3600 if rook else 3577,3))
    if not needs:
        return dict(action="resume",reason="supplied")
    # Prefer an affordable normal potion over exhausting quest funds.
    if needs and needs[0][0]==7643:
        alternatives = [needs,[(266,2),*needs[1:]]]
    else:
        alternatives = [needs]
    plans = [quote(s,prices,weights,basket) for basket in alternatives]
    return next((p for p in plans if p["action"]=="restock"),plans[0])


def quote(s,prices,weights,needs):
    orders = []
    for item,qty in needs:
        shop,limit = OFFERS[item]
        price = prices.get((shop,item))
        weight = weights.get(item)
        if type(price)!=int or not 0<price<=limit or type(weight)!=int or weight<=0:
            return dict(action="hold",reason="offer_unverified",item=item)
        orders.append(dict(shop=shop,item=item,qty=qty,cost=qty*price,weight=qty*weight))
    total = sum(o["cost"] for o in orders)
    if total>s.gold-s.reserve:
        return dict(action="hold",reason="quest_funds",needed=total)
    # Conservative, even if some supplies can stack.
    if sum(o["weight"] for o in orders)>s.capacity or sum(o["qty"] for o in orders)>s.slots:
        return dict(action="hold",reason="inventory_space")
    return dict(action="restock",orders=orders,cost=total)


class Survival:
    """One request at a time. An ambiguous receipt stops automatic repetition."""
    def __init__(self):
        self.pending = None
        self.ready = self.meal = 0
        self.hold = None
        self.trade_ready = 0

    def request(self,s,kind,item,qty=-1,cost=0):
        self.pending = (s.now,kind,item,s.stock.get(item,0),s.hp,s.mp,s.gold,qty,cost)
        if kind=="buy":
            self.trade_ready = s.now+750
        else:
            self.ready = s.now+1650
        if kind=="eat":
            self.meal = s.now+144000
        return dict(action=kind,item=item,qty=abs(qty),cost=cost)

    def tick(self,s,prices,weights,*,trade=None):
        if (min(s.gold,s.reserve,s.capacity,s.slots,s.now,*s.stock.values(),*s.protected.values())<0
                or s.level<1):
            return dict(action="hold",reason="invalid_inventory")
        if not 0<s.hp<=s.max_hp or not 0<=s.mp<=s.max_mp or s.town not in ("Thais","Rookgaard"):
            return dict(action="hold",reason="invalid_or_dead")
        if self.pending:
            when,kind,item,before,hp,mp,gold,qty,cost = self.pending
            delta = s.stock.get(item,0)-before
            ok = s.visible and delta==qty and (
                (kind=="buy" and gold-s.gold==cost) or kind=="eat" or
                (kind=="heal" and s.hp>hp) or (kind=="mana" and s.mp>mp))
            if ok:
                self.pending = None
                return dict(action="receipt",kind=kind,item=item)
            if 0<=s.now-when<2200:
                if s.threats or s.fighting or (kind!="heal" and s.hp*2<=s.max_hp):
                    return dict(action="retreat",reason="danger_while_pending")
                return dict(action="wait",reason="pending")
            self.hold = "unverified_"+kind
            self.pending = None
        danger = bool(s.threats or s.fighting)
        if self.hold or not s.visible:
            return dict(action="retreat" if danger or s.hp*2<=s.max_hp else "hold",reason=self.hold or "inventory_hidden")
        critical = s.hp*2<=s.max_hp
        low = critical or s.hp*100<s.max_hp*75 or (s.town=="Rookgaard" and s.hp<min(s.max_hp,130))
        if low:
            item = next((i for i in s.health_items() if s.available(i)),None)
            if item and s.now>=self.ready:
                return self.request(s,"heal",item)
            if danger or critical:
                return dict(action="retreat",reason="health_risk")
            if item:
                return dict(action="wait",reason="cooldown")
            if not s.hungry or not any(s.available(i) for i in s.foods()):
                return dict(action="hold",reason="recover_before_travel")
        if danger:
            if (len(s.threats)!=1 or s.threats[0]!="rat" or s.blocker!="rat"
                    or s.damage>7 or s.combat_ms>=8000 or s.hp*100<s.max_hp*90
                    or (s.town=="Rookgaard" and s.hp<=135)):
                return dict(action="retreat",reason="unsafe_encounter")
            return dict(action="monitor" if s.fighting else "attack",target="rat")
        if not low and s.mp*100<s.max_mp*30 and s.available(268):
            if s.now<self.ready:
                return dict(action="wait",reason="cooldown")
            return self.request(s,"mana",268)
        if s.hungry and s.now>=max(self.meal,self.ready):
            food = next((i for i in s.foods() if s.available(i)),None)
            if food:
                return self.request(s,"eat",food)
        if low:
            return dict(action="wait",reason="recover_before_travel")
        if s.pz_locked:
            return dict(action="wait",reason="combat_lock")
        plan = restock(s,prices,weights)
        if plan["action"]=="restock" and trade is not None:
            if s.now<self.trade_ready:
                return dict(action="wait",reason="trade_cooldown")
            order = plan["orders"][0]
            if order["shop"]!=trade:
                return dict(action="hold",reason="wrong_vendor")
            return self.request(s,"buy",order["item"],order["qty"],order["cost"])
        return plan
