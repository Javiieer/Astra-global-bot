"""Read-only evidence evaluator; this module neither plays nor collects game state."""
from bot.quest_catalog import load_catalog


def santiago_quest():
    """Load the versioned lab contract, not the public Wiki at runtime."""
    return load_catalog()["the_beginning_v1"]


def check_transition(milestone, before, after, *, quest=None):
    """Return evidence status, not a live attestation. Both snapshots must be trusted by the caller."""
    quest = quest if quest is not None else santiago_quest()
    contract = quest["lab_contract"]
    expected = contract["milestones"][milestone]
    for snap in (before, after):
        if not isinstance(snap, dict):
            return "BLOCKED"
        if snap.get("source") not in ("LAB_QUEST_KV", "TEST"):
            return "BLOCKED"
        if snap.get("client_version") != quest["client_version"] or snap.get("quest_kv") != contract["quest_kv"]:
            return "BLOCKED"
        for key in ("world_sha256", "spawn_xml_sha256", "npc_lua_sha256"):
            if snap.get(key) != contract[key]:
                return "BLOCKED"
        for key in ("session_id", "character_id"):
            if not isinstance(snap.get(key), str) or not snap[key].strip():
                return "BLOCKED"
        for key in ("seq", "journal"):
            if type(snap.get(key)) is not int or snap[key] < 0:
                return "BLOCKED"
        if ("tutorial_chest_50080_not_claimed" in contract.get("guards", ())
                and snap.get("chest_50080_claimed") is not False):
            return "BLOCKED"

    if any(before[k] != after[k] for k in ("session_id", "character_id", "source")):
        return "BLOCKED"
    if after["seq"] <= before["seq"] or before["journal"] != expected["before"]:
        return "BLOCKED"
    if after["journal"] == before["journal"]:
        return "NO_CHANGE"
    if after["journal"] != expected["after"]:
        return "UNEXPECTED_TRANSITION"
    return "TEST_CONFIRMED" if after["source"] == "TEST" else "TRANSITION_CONFIRMED"
