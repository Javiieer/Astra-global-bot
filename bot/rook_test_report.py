"""Summarize local pilot evidence without sending any game command."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

START = [32097, 32220, 7]
END = [32097, 32219, 7]
REPORTS = Path(__file__).resolve().parents[1] / "data" / "player-tester-reports"


def movement_case(folder: Path) -> dict[str, Any]:
    attempts: list[dict[str, Any]] = []
    ignored = 0
    for path in sorted(folder.glob("rook-step-*.json")):
        try:
            if path.stat().st_size > 16384:
                raise ValueError("oversize")
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("invalid record")
            ident = data.get("id")
            status = data.get("status")
            if (data.get("mode") != "LIVE_PILOT" or data.get("character") != "TestQA"
                    or data.get("action") != "walk_north" or data.get("from") != START
                    or data.get("expected") != END or not isinstance(ident, str)
                    or not re.fullmatch(r"[a-f0-9]{24}", ident) or path.name != f"rook-step-{ident}.json"
                    or type(data.get("recorded_at")) is not int or data["recorded_at"] < 1
                    or status not in ("CONFIRMED", "NO_CLIENT", "NO_RECEIPT", "FAILED", "UNVERIFIED_TELEMETRY")
                    or (status == "CONFIRMED" and
                        (data.get("observed") != END or data.get("client_status") != "moved"))):
                raise ValueError("invalid record")
            attempts.append(data)
        except (OSError, UnicodeError, ValueError):
            ignored += 1
    if not attempts:
        return {"case": "single_step", "result": "NOT_RUN", "ignored": ignored}
    last = max(attempts, key=lambda a: (a["recorded_at"], a["id"]))
    return {
        "case": "single_step", "result": "PASS" if last["status"] == "CONFIRMED" else "BLOCKED",
        "recorded_at": last["recorded_at"], "run_id": last["id"], "runner_status": last["status"],
        "from": START, "expected": END, "observed": last.get("observed"), "ignored": ignored,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=REPORTS, help="Read-only evidence directory")
    args = parser.parse_args()
    step = movement_case(args.reports)
    print(json.dumps({
        "scope": "rookgaard_lab_8.60",
        "source": "saved_pilot_report_not_current_session",
        "movement": step,
        "multi_step_route": {"result": "NOT_RUN", "reason": "No multi-step result in this pilot"},
        "the_beginning": {"result": "NOT_RUN", "reason": "No quest result in this pilot"},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
