"""Build single-reward routes from the pinned Rookgaard map and Mateuz rewards."""
import json
from pathlib import Path
import re
import sys

from bot.field_map import graph, shop_positions
from bot.terrain_lab import read_items, read_region, classify, plan

HOME = (32097, 32220, 7)
REWARDS = {"student-book": (64135, 7879), "combat-knife": (64119, 3292)}


def compile_quest(data, slug):
    uid, item = REWARDS[slug]
    source = (data / "scripts/quests/alkurius/edron_rewards.lua").read_text(encoding="utf-8")
    matches = re.findall(r'\[(\d+)\] = \{quest = "([a-z-]+)", item = (\d+), position = Position\((\d+), (\d+), (\d+)\)\}', source)
    (goal,) = [tuple(map(int, pos)) for key, name, reward, *pos in matches
               if name == slug and int(key) == uid and int(reward) == item]
    catalog = read_items(data/"items/items.otb", data/"items/items.xml")
    tiles = read_region(data/"world/OTMap-ClientID.otbm", (32060,32160,32132,32250), [7,8])
    for tile in tiles.values():
        classify(tile, catalog)
    if 2473 not in tiles[goal].ids:
        raise ValueError("Reward box missing in the lab map")
    out = plan(tiles, HOME, goal, 1, avoid=[goal])
    if not out or not plan(tiles, out[-1]["expected"], HOME, 0, avoid=[goal]):
        raise ValueError("No known round trip to reward")
    name = catalog[item].name
    if not re.fullmatch("[a-z ]+", name):
        raise ValueError("Unknown item name")
    return dict(navigation=graph(data, tiles, shops=True), positions=shop_positions(data,tiles,("Lily","Norma")),
                start=HOME, target=goal, reward=item,
                label=name, uid=uid, slug=slug)


if __name__ == "__main__":
    print(json.dumps(compile_quest(Path(sys.argv[1]), sys.argv[2])))
