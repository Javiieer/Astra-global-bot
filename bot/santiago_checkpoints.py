"""Import the pinned lab observer's checkpoints, not NPC chat, into the quest panel."""
import argparse
import json
from pathlib import Path
import re

from bot.quest_evidence import santiago_quest
from bot.quest_runs import EVIDENCE_ROOT

TAG = re.compile(r"^QUESTQA Rook Tutorial Scout (QUEST_CHECKPOINT|QUEST_REJECTED) ([0-9a-f]{32})_([1-4]) journal=([0-9]+) previous=(nil|[0-9]+)$")
EXPECTED = (0, 1, 1, 2)


def verified_steps(report, lines):
    run = report.get("Run")
    if not isinstance(run, str) or not re.fullmatch(r"[0-9a-f]{32}", run):
        raise ValueError("invalid run")
    quest = santiago_quest()
    c = quest["lab_contract"]
    evidence = []
    rejected = False
    offset = 0
    for line in lines:
        m = TAG.fullmatch(line.strip())
        if not m or m[2] != run:
            continue
        seq, journal = int(m[3]), int(m[4])
        prev = str(evidence[-1]["journal"]) if evidence else "nil"
        failed = m[1] == "QUEST_REJECTED"
        if not evidence and not failed and seq == 2 and journal == 1 and m[5] == "nil":
            offset = 1
        if (rejected or seq != len(evidence) + offset + 1 or m[5] != prev or not 0 <= journal <= 11
                or (failed and (seq not in (2, 4) or journal == EXPECTED[seq - 1]))
                or (not failed and journal != EXPECTED[seq - 1])):
            raise ValueError("invalid checkpoint order or journal")
        rejected = failed
        evidence.append(dict(source="LAB_QUEST_KV", client_version="8.60",
                             quest_kv=c["quest_kv"], character_id="Rook Tutorial Scout",
                             session_id=run, seq=seq, journal=journal,
                             chest_50080_claimed=False, **{key: c[key] for key in
                             ("world_sha256", "spawn_xml_sha256", "npc_lua_sha256")}))
    return [
        dict(milestone=quest["completion_criteria"][i], before=evidence[a - offset], after=evidence[b - offset])
        for i, (a, b) in enumerate(((0, 1), (2, 3))) if a >= offset and len(evidence) + offset > b
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--relog", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--weapon", action="store_true")
    modes.add_argument("--cellar", action="store_true")
    modes.add_argument("--hunt", action="store_true")
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8-sig"))
    if report.get("Suite") != "santiago-pilot.lua" or args.report.stem != report.get("Run"):
        raise ValueError("wrong suite/report")
    from bot.quest_qa_report import write_report

    run = report["Run"]
    lines = args.report.with_suffix(".log").read_text(encoding="utf-8-sig").splitlines()
    steps = [] if (args.weapon or args.cellar or args.hunt) else verified_steps(report, lines)
    quest = santiago_quest()
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    status = report.get("Status")
    if (args.report.parent.parent / "ram-stop.json").is_file():
        status = "BLOCKED"
    elif status not in ("PASS", "FAIL", "ERROR", "BLOCKED"):
        status = "ERROR"
    attempt = EVIDENCE_ROOT / (quest["id"] + ".attempt.json")
    staging = attempt.with_name(attempt.name + "." + run + ".tmp")
    tokens = set(line.strip() for line in lines)
    prefix = "QUESTQA Rook Tutorial Scout message ASTRA_SANTIAGO_V1 " + run
    chest = status == "PASS" and prefix + "_5 2 1 1" in tokens and prefix + "_6 3 1 1" in tokens
    if args.hunt:
        prior = json.loads(attempt.read_text(encoding="utf-8-sig"))
        if prior.get("cellar_status") != "PASS":
            raise ValueError("hunt segment lacks verified entrance checkpoint")
        checks = {prefix + suffix for suffix in ("_1 4 1 1", "_2 4 1 1")}
        counts = [int(m[1]) for l in lines if (m := re.fullmatch(
            r"QUESTQA Rook Tutorial Scout CAVE_LEGS_IN_BAG ([0-9]{1,3})", l.strip()))]
        checkpoint = any(re.fullmatch(r"QUESTQA Rook Tutorial Scout OK Confirmar patas en bolsa y registrar checkpoint position=320(?:29|3[0-9]|4[0-2]),322[89][0-9],9", l) for l in tokens)
        verified = status == "PASS" and checks <= tokens and counts and counts[-1] >= 3 and checkpoint
        cases = report.get("Cases")
        case = cases[0] if isinstance(cases, list) and len(cases) == 1 and isinstance(cases[0], dict) else {}
        point = case.get("position", "")
        reason = "LOW_RAM" if status == "BLOCKED" else case.get("reason")
        new = prior | {"hunt_status": "PASS" if verified else "UNCONFIRMED", "hunt_run": run,
                       "hunt_legs": counts[-1] if counts else None,
                       "hunt_explored": sum(bool(re.fullmatch(r"QUESTQA Rook Tutorial Scout CAVE_EXPLORE arrived 320[234][0-9],322[89][0-9],9", l)) for l in tokens),
                       "hunt_position": point if isinstance(point, str) and re.fullmatch(r"320(?:29|3[0-9]|4[0-2]),322[89][0-9],9", point) else None,
                       "hunt_reason": reason if reason in ("step_timeout", "assertion", "disconnected", "LOW_RAM") else None}
        if status == "BLOCKED" and not counts and prior.get("hunt_position"):
            # No live evidence was captured; retain the last confirmed resume point.
            new["hunt_legs"] = prior.get("hunt_legs")
            new["hunt_position"] = prior["hunt_position"]
        staging.write_text(json.dumps(new), encoding="utf-8")
        staging.replace(attempt)
        write_report()
        return
    if args.cellar:
        prior = json.loads(attempt.read_text(encoding="utf-8-sig"))
        if prior.get("weapon_verified") is not True:
            raise ValueError("cellar segment lacks verified weapon checkpoint")
        checks = {prefix + suffix for suffix in ("_1 4 1 1", "_2 4 1 1")}
        checks |= {"QUESTQA Rook Tutorial Scout OK Confirmar llegada a la cueva de cucarachas position=32035,32285,9",
                   "QUESTQA Rook Tutorial Scout OK Confirmar el arma del encargo al volver a entrar position=32033,32273,6"}
        walks = sum(bool(re.match(r"^QUESTQA Rook Tutorial Scout OK (lab|detour) walk ", line)) for line in lines)
        verified = status == "PASS" and checks <= tokens and walks > 0
        new = prior | {"cellar_status": "PASS" if verified else "UNCONFIRMED",
                       "cellar_walks": walks, "cellar_run": run}
        staging.write_text(json.dumps(new), encoding="utf-8")
        staging.replace(attempt)
        write_report()
        return
    if args.weapon:
        prior = json.loads(attempt.read_text(encoding="utf-8-sig"))
        if not (prior.get("chest_returned") is True and prior.get("relog_verified") is True):
            raise ValueError("weapon segment lacks verified prior checkpoint")
        checks = {prefix + suffix for suffix in ("_1 3 1 1", "_2 3 1 1", "_3 4 1 1")}
        checks |= {"QUESTQA Rook Tutorial Scout OK " + step + " position=32033,32273,6" for step in (
            "Confirmar el abrigo equipado en armadura",
            "Verificar que aun no lleva el arma del encargo",
            "Confirmar el arma 3270 equipada en la mano",
        )}
        verified = status == "PASS" and checks <= tokens
        new = prior | {"weapon_status": "PASS" if verified else "UNCONFIRMED",
                       "weapon_run": run}
        if verified:
            new["weapon_verified"] = True
        staging.write_text(json.dumps(new), encoding="utf-8")
        staging.replace(attempt)
        write_report()
        return
    if args.relog:
        prior = json.loads(attempt.read_text(encoding="utf-8-sig"))
        if prior.get("chest_returned") is not True or status != "PASS" or prefix + "_6 3 1 1" not in tokens:
            raise ValueError("persistence was not confirmed")
        staging.write_text(json.dumps(prior | {"relog_verified": True}), encoding="utf-8")
        staging.replace(attempt)
        write_report()
        return
    staging.write_text(json.dumps({"status": status, "chest_returned": chest, "confirmed_walks": sum(
        bool(re.match(r"^QUESTQA Rook Tutorial Scout OK (lab|detour) walk ", line))
        for line in lines)}), encoding="utf-8")
    staging.replace(attempt)
    if not steps:
        write_report()
        return
    target = EVIDENCE_ROOT / (quest["id"] + ".json")
    if steps[0]["milestone"] != quest["completion_criteria"][0]:
        from bot.quest_evidence import check_transition
        prior = json.loads(target.read_text(encoding="utf-8-sig"))["steps"][0]
        if (prior["milestone"] != quest["completion_criteria"][0]
                or check_transition(**prior, quest=quest) != "TRANSITION_CONFIRMED"
                or prior["after"]["character_id"] != steps[0]["before"]["character_id"]
                or prior["after"]["journal"] != steps[0]["before"]["journal"]):
            raise ValueError("resume has no valid persisted previous checkpoint")
        steps.insert(0, prior)
    tmp = target.with_name(target.name + "." + report["Run"] + ".tmp")
    tmp.write_text(json.dumps(dict(source="LAB_QUEST_KV", quest_id=quest["id"], steps=steps)),
                   encoding="utf-8")
    tmp.replace(target)
    write_report()


if __name__ == "__main__":
    main()
