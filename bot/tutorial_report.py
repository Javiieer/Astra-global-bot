"""Summarize one isolated Astra tutorial. Never infer a map defect from a timeout."""
import csv
import json
import sys
from pathlib import Path

CHECKS = {
    "Santiago": ["second claim rejected for bag", "equip item 3562", "equip item 3270",
                 "second claim rejected for torch", "hunt and loot 3 x 7882",
                 "Santiago paid 100 EXP", "Auto-comer pescado", "ask about Zirella"],
    "Zirella": ["break a branch", "deliver firewood", "Zirella added 50 EXP",
                "open Zirella", "second claim rejected for shovel", "dig open",
                "second claim rejected for rope", "rope at 32067,32265,8"],
    "Carlos": ["Carlos opens outfit", "hunt and loot 1 x 3577", "sell one piece",
               "Carlos confirms the tutorial"],
    "Puente": ["Confirmar cruce del puente"],
}


def summarize(stage):
    reports = list((stage / "reports").glob("*.json"))
    report = json.loads(reports[0].read_text("utf-8-sig")) if len(reports) == 1 else {}
    stop = stage / "ram-stop.json"
    memory = json.loads(stop.read_text("utf-8-sig")) if stop.exists() else {}
    steps = []
    if report:
        log = reports[0].with_suffix(".log")
        marker = f"QUESTQA run {report['Run']} STEP "
        if log.exists():
            with log.open(encoding="utf-8-sig") as stream:
                for line in stream:
                    if marker in line:
                        steps.append(json.loads(line.split(marker, 1)[1]))
    valid = all(s["step"] == n for n, s in enumerate(steps, 1))
    passed = [s["label"] for s in steps if s["status"] == "PASS"]
    missing = {npc: [key for key in keys if not any(label.startswith(key) for label in passed)]
               for npc, keys in CHECKS.items()}
    failure = next((s for s in steps if s["status"] != "PASS"), None)
    case = (report.get("Cases") or [{}])[0]
    resumed = bool(passed and passed[0] == "verify saved shovel checkpoint")
    if resumed:
        missing = {k:v for k,v in missing.items() if k in ("Carlos","Puente")}
        missing["Salida"] = [key for key in CHECKS["Zirella"][-3:] if not any(label.startswith(key) for label in passed)]
    already_open = report and log.exists() and "PILE_ALREADY_OPEN 7755" in log.read_text("utf-8-sig")
    ok = (valid and not memory and not failure and not any(missing.values())
          and report.get("Status") == case.get("status") == "PASS"
          and case.get("position") == "32075,32246,7")
    reason = memory.get("reason") or report.get("Reason") or case.get("reason")
    minimum = None
    trace = stage / "ram-samples.csv"
    if trace.exists():
        with trace.open() as stream:
            minimum = min((int(row["free_mib"]) for row in csv.DictReader(stream)), default=None)
    result = dict(scope="pile_to_bridge" if resumed else "full", pile_already_open=bool(already_open), run=report.get("Run"), character=case.get("name"), steps=len(passed),
                  status="PASS" if ok else "UNVERIFIED", min_free_mib=minimum,
                  reason=None if ok else reason or "incomplete_evidence",
                  missing=missing, failure=failure, last=steps[-1] if steps else None)
    output = stage / "tutorial-summary.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(result["status"], result["reason"] or "", output)
    return ok


if __name__ == "__main__":
    sys.exit(0 if summarize(Path(sys.argv[1])) else 1)
