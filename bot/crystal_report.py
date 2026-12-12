"""Join Astra events with post-logout evidence. Fail closed on incomplete runs."""
import csv
import json
import re
import sys
from pathlib import Path

CASES = [
    ("early", "1:1:0", ["early", "after 8453"]),
    ("missing", "2:0:0", ["missing", "after 0"]),
    ("charge", "2:0:1", ["charge", "transformed", "repeat", "after 8225"]),
    ("present", "2:1:0", ["present", "show", "accept", "after 8453"]),
    ("reject", "2:1:0", ["return", "reject", "after 8453"]),
    ("charged", "3:0:1", ["return", "show", "news", "accept", "after 8225"]),
]


MERCHANT = [
    ("locked", "8:5:0:0", ["trade refused", "money unchanged"]),
    ("exact", "9:0:1:0", ["offer 50000", "buy 8453"]),
    ("change", "9:1:1:0", ["offer 50000", "buy 8453"]),
]


def evaluate(report, steps, saved, scenarios=CASES):
    cases = report.get("Cases") or []
    rows = []
    for i, (task, expected, labels) in enumerate(scenarios, 1):
        matches = [c for c in cases if c.get("index") == i]
        case = matches[0] if len(matches) == 1 else {}
        events = [s for s in steps if s.get("case") == i]
        seen = [e.get("label") for e in events]
        complete = (
            case.get("task") == task and case.get("status") == "PASS"
            and re.fullmatch(r"Lab Soul [a-f0-9]{10} " + str(i), case.get("name", ""))
            and all(e.get("character") == case["name"] and e.get("task") == task
                    and e.get("status") == "PASS" and e.get("step") == n
                    for n, e in enumerate(events, 1))
            and seen[-len(labels)-1:] == labels + ["wait for safe logout"]
            and saved.count(f"{i}:{expected}") == 1
        )
        rows.append(dict(task=task, status="PASS" if complete else "UNVERIFIED",
                         reason=case.get("reason"), position=case.get("position"),
                         steps=len(events), last=seen[-1] if seen else None))
    ok = (report.get("Status") == "PASS" and report.get("Expected") == len(scenarios)
          and len(cases) == len(saved) == len(scenarios) and len({c["name"][:-2] for c in cases if c.get("name")}) == 1
          and all(row["status"] == "PASS" for row in rows))
    return dict(run=report.get("Run"), status="PASS" if ok else "UNVERIFIED",
                reason=report.get("Reason"), cases=rows)


def summarize(stage, merchant=False):
    paths = list((stage / "reports").glob("*.json"))
    report, steps = {}, []
    extra = {"SUPPLY": [], "NAV": [], "RESTOCK": []}
    if len(paths) == 1:
        report = json.loads(paths[0].read_text("utf-8-sig"))
        log = paths[0].with_suffix(".log")
        marker = f"QUESTQA run {report['Run']} "
        if log.exists():
            with log.open(encoding="utf-8-sig") as stream:
                for line in stream:
                    if marker not in line:
                        continue
                    kind, _, payload = line.split(marker, 1)[1].partition(" ")
                    if kind == "STEP":
                        steps.append(json.loads(payload))
                    elif kind in extra:
                        extra[kind].append(json.loads(payload))
    saved = stage / "saved.tsv"
    result = evaluate(report, steps, saved.read_text("utf-8-sig").splitlines() if saved.exists() else [],
                      MERCHANT if merchant else CASES)
    result.update(supplies=extra["SUPPLY"], navigation=extra["NAV"], restock=extra["RESTOCK"])
    if merchant and any(e["label"] == "check supplies before dialogue" for e in steps):
        purchased = {e["item"] for e in extra["RESTOCK"] if e["status"] == "CONFIRMED"
                     and e["cash_before"] - e["cash_after"] == e["cost"] and e["case"] == 1
                     and e["cash_after"] >= 50000 and e["after"] > e["before"] == 0}
        returned = any(e["case"] == 1 and e["label"] == "return to quest after purchases"
                       and e["status"] == "PASS" for e in steps)
        if purchased != {3577, 7643, 268} or not returned:
            result.update(status="UNVERIFIED", reason=result["reason"] or "restock_incomplete")
    if (stage / "ram-stop.json").exists():
        result.update(status="UNVERIFIED", reason="ram_stop")
    trace = stage / "ram-samples.csv"
    if trace.exists():
        with trace.open() as stream:
            samples = list(csv.DictReader(stream))
        result["min_free_mib"] = min((int(s["free_mib"]) for s in samples), default=None)
        result["peak_client_mib"] = max((int(s["qa_working_mib"]) for s in samples), default=None)
    path = stage / "crystal-summary.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result["status"], path)
    return result["status"] == "PASS"


if __name__ == "__main__":
    sys.exit(0 if summarize(Path(sys.argv[1]), "--merchant" in sys.argv[2:]) else 1)
