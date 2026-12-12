import json
from pathlib import Path
from bot.astra_interface import SimulatedAdapter, ActionMode
from bot.player_engine import PlayerEngine, PlayerState

base = Path(".")
fixture_path = base / "bot" / "fixtures" / "rookgaard_v1.json"
with open(fixture_path, "r", encoding="utf-8") as f:
    fixture = json.load(f)

# Bloquear todo alrededor del NPC (8,5)
npc = fixture["fixture"]["npcs"][0]
for dx in (-1, 0, 1):
    for dy in (-1, 0, 1):
        if dx == 0 and dy == 0:
            continue
        fixture["fixture"]["blocked_tiles"].append(
            {"x": npc["x"] + dx, "y": npc["y"] + dy}
        )
fixture["fixture"]["blocked_tiles"].append({"x": 7, "y": 5})
fixture["fixture"]["blocked_tiles"].append({"x": 9, "y": 5})

adapter = SimulatedAdapter(fixture)
adapter.set_start_position(0, 0, 0)
engine = PlayerEngine(
    adapter=adapter,
    session_id="test_replan",
    start_x=0,
    start_y=0,
    start_z=0,
    target_npc_id="npc_1",
    max_steps=50,
    mode=ActionMode.SIMULATED,
)

state = engine.run(step_delay=0.0)
print(f"state: {state.state}")
print(f"stop_reason: {state.stop_reason}")
print(f"steps_taken: {state.steps_taken}")
print(f"replans: {state.replans}")
print(f"In expected set: {state.state in (PlayerState.BLOCKED, PlayerState.ERROR, PlayerState.STOPPED)}")
