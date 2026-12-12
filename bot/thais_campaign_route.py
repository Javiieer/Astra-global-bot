"""Compile non-executable navigation candidates for Rookgaard → Thais."""
import argparse
import json
from pathlib import Path
from bot.terrain_lab import classify, digest, plan, read_items, read_region

NPC = {
    "Cipfried": (32096,32219,7), "The Oracle": (32104,32190,6),
    "Knight Hykrion": (32089,31992,7), "Captain Kurt": (32097,31964,6),
    "Captain Bluebear": (32310,32210,6), "Guide Luke": (32319,32208,6),
    "Naji": (32342,32228,7), "Gorn": (32377,32200,7), "Sam": (32361,32198,7),
    "Quentin": (32369,32240,7), "Suzy": (32321,32258,7),
}
W = {
    "rookgaard": ((32075,32180,32118,32236), (5,6,7,8,9)),
    "destiny": ((32067,31954,32122,32038), (5,6,7,8)),
    "thais": ((32297,32188,32392,32265), (4,5,6,7,8,9)),
}

def compile_plan(lab):
    d=lab/"data"
    world=d/"world/OTMap-ClientID.otbm"
    otb=d/"items/items.otb"
    xml=d/"items/items.xml"
    wanted={world:"e28aca8065b44d8910c9fb20790d2ef5b54590c1ab2cd1985a576967a3dbfc4a",
            otb:"fbba97522dc39cc927a765c4d7ea916df29c9f3cf49a652e1402956904f0c45e",
            xml:"5f91390201f3c4c8548e99bd4ea7a8cc6e4cf8e31d92d97ccb941417f6a9bac7",
            d/"world/OTMap-spawn.xml":"58835f3d747beeecadeedbd667257cba5c7166f9e9547e69fa0a35cc8b735893",
            d/"lib/core/position.lua":"14760283ba2294cc115f5bbd9f51856b04118ce311f2550c59422056e26dde99",
            d/"scripts/actions/others/teleport.lua":"ba001b604d77868ecf9c9269e74746b31175421f8927ee7109c1b669464ee90a"}
    if any(digest(f)!=h for f,h in wanted.items()):
        raise ValueError("campaign sources changed")
    items=read_items(otb,xml)
    output={"version":"8.60","mode":"PLAN_ONLY","world_town_ids":{"Rookgaard":6,"Island of Destiny":20,"Thais":2},
            "input_sha256":{p.name:h for p,h in wanted.items()},"npc_spawns":NPC,"segments":[],
            "transitions":[
                {"id":"oracle_to_destiny","source":"The Oracle","requires":["observed_level_8_or_9","rookgaard_resident","no_vocation","dialogue_confirmation"],"expected_arrival":[32091,32027,7],"status":"NOT_RUN"},
                {"id":"kurt_to_thais","source":"Captain Kurt","requires":["island_of_destiny_resident","vocation_chosen","at_most_1000_gold_carried","confirm_thais"],"expected_arrival":[32310,32210,6],"status":"NOT_RUN"}
            ]}
    def leg(tiles,id,start,goal,radius=0):
        if start is None:
            output["segments"].append({"id":id,"status":"BLOCKED_PREDECESSOR","goal":goal})
            return None
        path=plan(tiles,start,goal,radius,avoid=set(NPC.values())-{start},max_steps=240)
        end=path[-1]["expected"] if path else start
        output["segments"].append({"id":id,"start":start,"goal":goal,"arrival":end if path is not None else None,
              "status":"STATIC_CANDIDATE" if path is not None else "NO_STATIC_ROUTE",
              "live":"NOT_RUN","steps":path or []})
        return end if path is not None else None
    for name,(bounds,floors) in W.items():
        tiles=read_region(world,bounds,floors)
        for tile in tiles.values():
            classify(tile,items)
        if name=="rookgaard":
            leg(tiles,"temple_to_oracle",(32097,32220,7),NPC["The Oracle"],1)
        elif name=="destiny":
            a=leg(tiles,"destiny_spawn_to_knight",(32091,32027,7),NPC["Knight Hykrion"],1)
            leg(tiles,"trainer_to_kurt",a,NPC["Captain Kurt"],1)
        elif name=="thais":
            a=(32310,32210,6)
            for id, goal, radius in (
                ("port_to_guide",NPC["Guide Luke"],1),
                ("guide_to_depot",(32321,32212,7),0),
                ("depot_to_suzy",NPC["Suzy"],1),
                ("bank_to_temple",(32369,32241,7),0),
                ("temple_to_supplies",NPC["Gorn"],1),
                ("supplies_to_equipment",NPC["Sam"],1),
                ("equipment_to_depot",(32321,32212,7),0),
                ("depot_to_harbour_ladder",(32321,32211,7),0),
            ):
                a=leg(tiles,id,a,goal,radius)
            upper=(32321,32212,6)
            tile=tiles.get(upper)
            ready=a==(32321,32211,7) and 1948 in tiles[a].ids and tile and tile.terrain=="ground"
            output["transitions"].append({
                "id":"depot_ladder_to_harbour_floor","action":"normal_use","item_id":1948,
                "at":[32321,32211,7],"expected_arrival":upper,
                "status":"STATIC_CANDIDATE" if ready else "NEEDS_LIVE_LANDING",
                "live":"NOT_RUN","requires":["verify_ladder_item","confirm_actual_upper_position_before_continuing"]
            })
            leg(tiles,"upper_floor_to_port",upper if ready else None,NPC["Captain Bluebear"],1)
            leg(tiles,"optional_depot_to_naji",(32321,32212,7),NPC["Naji"],1)
    if any(digest(f)!=h for f,h in wanted.items()):
        raise ValueError("campaign sources changed during compilation")
    return output

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=compile_plan(args.lab)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
    for s in result["segments"]:
        print(s["id"],s["status"],len(s.get("steps",[])),s.get("arrival"))

if __name__=="__main__":
    main()
