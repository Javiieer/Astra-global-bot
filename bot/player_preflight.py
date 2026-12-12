"""Readiness report for the real 8.60 player tester; never drives a client."""
from __future__ import annotations

import json
import socket
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
TEST = "rookgaard-player-movement"
PORTS = {"mariadb_lab": 3307, "tfs_login_lab": 7171, "tfs_game_lab": 7172, "bot_backend": 8091}


def listening(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def readiness(probe=listening) -> dict:
    ports = {name: {"port": port, "tcp_reachable": probe(port)} for name, port in PORTS.items()}
    missing = [name for name, check in ports.items() if not check["tcp_reachable"]]
    return {
        "schema_version": 1,
        "record_type": "player_tester_preflight",
        "environment": "loopback_lab_only",
        "protocol": "8.60",
        "test": TEST,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "preflight": "BLOCKED",
        "live_test": "NOT_RUN",
        "checks": {"tcp_only_not_process_identity": ports, "action_and_confirmation_verified": False},
        "blockers": (["No TCP: " + ", ".join(missing)] if missing else [])
        + ["No verified Astra live action/observation adapter; no game commands sent."],
        "evidence": [],
    }


def main() -> None:
    report = readiness()
    target = ROOT / "data" / "player-tester-reports"
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"preflight-{uuid4()}.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(path.relative_to(ROOT))
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
