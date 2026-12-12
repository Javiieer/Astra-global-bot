"""Small local summaries. Never serve raw logs, paths or account data."""
import ctypes
import json
import os
from pathlib import Path
import re
import time
from threading import Lock

RUNS = Path(__file__).resolve().parents[3] / "runtime-local" / "santiago-runner-860"
_guard = Lock()
_cache = None
_refresh = 0.0


def recent():
    global _cache, _refresh
    with _guard:
        if _cache is not None and time.monotonic() < _refresh:
            return _cache
        reports = []
        for folder in RUNS.glob("*/reports"):
            if not re.fullmatch("[a-f0-9]{32}", folder.parent.name):
                continue
            for path in folder.glob("*.json"):
                try:
                    if not re.fullmatch("[a-f0-9]{32}", path.stem):
                        continue
                    stat = path.stat()
                    if stat.st_size > 2_000_000:
                        continue
                    data = json.loads(path.read_text("utf-8-sig"))
                    if data["Run"] != path.stem or data["Server"]["Protocol"] != 860:
                        continue
                    cases = data.get("Cases") or []
                    case = cases[0] if cases else {}
                    reports.append(dict(run=path.stem, when=int(stat.st_mtime),
                                        task=str(case.get("task") or data["Suite"])[:64],
                                        status=str(data["Status"])[:24], count=len(cases),
                                        step=str(case.get("step") or "")[:96],
                                        position=str(case.get("position") or "")[:30]))
                except (OSError, KeyError, ValueError, AttributeError, TypeError):
                    continue
        _cache = sorted(reports, key=lambda r: r["when"], reverse=True)[:50]
        _refresh = time.monotonic() + 30
        return _cache


def overview():
    memory = None
    if os.name == "nt":
        # MEMORYSTATUSEX, in 64-bit slots after the length/load pair.
        values = (ctypes.c_uint64 * 8)()
        values[0] = ctypes.sizeof(values)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(values)):
            memory = {"free": values[2] // 1048576, "total": values[1] // 1048576}
    return {"memory": memory, "reports": recent()}
