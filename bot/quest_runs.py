"""Derive panel status from the lab's local evidence; no endpoint accepts writes."""
from pathlib import Path

from bot.quest_catalog import _read

EVIDENCE_ROOT = Path(__file__).resolve().parents[1] / "data" / "quest-evidence"


def summarize_quest(quest, root=EVIDENCE_ROOT):
    from bot.quest_evidence import check_transition

    pending = {"status": "PENDING_LIVE", "detail": None}
    try:
        meta = _read(Path(root) / (quest["id"] + ".attempt.json"))
        walks = meta.get("confirmed_walks")
        outcome = meta.get("status")
        if type(walks) is int and 0 <= walks <= 300 and outcome in ("PASS", "FAIL", "ERROR", "BLOCKED"):
            labels = {"PASS": "piloto ejecutado; no equivale a misión completa",
                      "FAIL": "tramo no confirmado; revisar el caso",
                      "ERROR": "se interrumpió el entorno de prueba", "BLOCKED": "prueba bloqueada"}
            pending["last_attempt"] = f"{walks} pasos confirmados; {labels[outcome]}."
            if meta.get("chest_returned") is True:
                pending["last_attempt"] += " Cofre, abrigo y regreso verificados; diario en 3."
            if meta.get("relog_verified") is True and meta.get("chest_returned") is True:
                pending["last_attempt"] += " Diario y recompensa confirmados al volver a entrar."
            if meta.get("weapon_verified") is True:
                pending["last_attempt"] += " Abrigo y arma equipados; diario de 3 a 4 verificado."
            elif meta.get("weapon_status") == "UNCONFIRMED":
                pending["last_attempt"] += " Tramo de equipamiento y arma sin confirmar."
            if meta.get("cellar_status") == "PASS" and type(meta.get("cellar_walks")) is int:
                pending["last_attempt"] += f" Cueva alcanzada en {meta['cellar_walks']} pasos; diario confirmado en 4."
            elif meta.get("cellar_status") == "UNCONFIRMED":
                pending["last_attempt"] += " Recorrido a la cueva sin confirmar."
            if meta.get("hunt_status") == "PASS":
                pending["last_attempt"] += " Tres patas conseguidas; entrega a Santiago pendiente."
            elif meta.get("hunt_status") == "UNCONFIRMED":
                pending["last_attempt"] += " Tramo de caza y botín sin confirmar."
                legs = meta.get("hunt_legs")
                if type(legs) is int and 0 <= legs <= 999:
                    pending["last_attempt"] += f" Botín esperado: 3 patas. Último observado: {legs}."
                reason = {"step_timeout": "El tramo agotó su tiempo.",
                          "assertion": "No se cumplió un control del bot.",
                          "disconnected": "El cliente perdió la conexión.",
                          "LOW_RAM": "El entorno alcanzó el límite de memoria."}.get(meta.get("hunt_reason"))
                if reason:
                    pending["last_attempt"] += " " + reason
                tiles = meta.get("hunt_explored")
                if type(tiles) is int and 0 < tiles <= 100:
                    pending["last_attempt"] += f" Posiciones de exploración confirmadas en el intento: {tiles}."
    except (OSError, ValueError, AttributeError, RecursionError):
        pass
    path = Path(root) / (quest["id"] + ".json")
    try:
        run = _read(path)
    except FileNotFoundError:
        return pending
    except (OSError, ValueError, RecursionError):
        return {"status": "BLOCKED", "detail": "No se pudo leer la evidencia local."}

    def report(status, key, text):
        return pending | {"status": status, "detail": f"{key}: {text}"}

    if not isinstance(run, dict) or run.get("source") != "LAB_QUEST_KV":
        return pending  # synthetic data is never presented as live.
    if run.get("quest_id") != quest["id"] or not isinstance(run.get("steps"), list):
        return {"status": "BLOCKED", "detail": "La evidencia no corresponde al contrato."}
    steps = run["steps"]
    expected = quest["completion_criteria"]
    if not steps or len(steps) > len(expected):
        return {"status": "BLOCKED", "detail": "La secuencia de evidencia no es válida."}
    origin = None
    last_seq = None
    last_journal = None
    for row, key in zip(steps, expected):
        if not isinstance(row, dict) or row.get("milestone") != key:
            return report("BLOCKED", key, "Falta este paso o está fuera de orden.")
        before, after = row.get("before"), row.get("after")
        parsed = check_transition(key, before, after, quest=quest)
        if parsed == "TEST_CONFIRMED":
            return pending
        if parsed == "BLOCKED" or not all(p.get("source") == "LAB_QUEST_KV" for p in (before, after)):
            return report("BLOCKED", key, "Faltan lecturas válidas del mismo personaje, sesión y revisión.")
        identity = before["session_id"], before["character_id"]
        if origin is not None and (identity[1] != origin[1] or (identity[0] == origin[0] and before["seq"] < last_seq)
                                   or (identity[0] != origin[0] and before["journal"] != last_journal)):
            return report("BLOCKED", key, "Cambió el personaje, la sesión o el orden de las lecturas.")
        origin, last_seq, last_journal = identity, after["seq"], after["journal"]
        if parsed in ("NO_CHANGE", "UNEXPECTED_TRANSITION"):
            want = quest["lab_contract"]["milestones"][key]["after"]
            return report("FAILED", key, f"Se esperaba diario {want}; se observó {after['journal']}.")
    if len(steps) < len(expected):
        return report("IN_PROGRESS", expected[len(steps)], "Aún no hay evidencia de este paso.")
    if quest["lab_contract"].get("coverage") == "full_quest":
        return {"status": "COMPLETE", "detail": "Todos los pasos de la misión se comprobaron en el lab."}
    return pending | {"status": "PILOT_VERIFIED", "detail": "Piloto verificado; todavía no cubre la misión completa."}

