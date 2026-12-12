"""Versioned, read-only mission catalog for the 8.60 lab."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "content" / "quests"
TARGET = "8.60"
MAX_BYTES = 1024 * 1024
TOKEN = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class CatalogError(ValueError):
    pass


def _unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise CatalogError("duplicate JSON field")
        out[key] = value
    return out


def _read(path):
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise CatalogError("catalog too large")
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _label(value):
    return isinstance(value, str) and 1 <= len(value.strip()) <= 250


def _token(value):
    return isinstance(value, str) and TOKEN.fullmatch(value) is not None


def _validate_quest(q, path):
    if not isinstance(q, dict) or not _token(q.get("id")) or not _label(q.get("name")):
        raise CatalogError(f"{path}: invalid quest")
    if q.get("client_version") != TARGET or q.get("client_version_ceiling") != TARGET:
        raise CatalogError(f"{path}: quest outside 8.60")
    if not _int(q.get("version"), 1, 999) or not _token(q.get("npc_id")) or not _label(q.get("npc_name")):
        raise CatalogError(f"{path}: invalid version or NPC")
    pos = q.get("start_position")
    if not isinstance(pos, dict) or not all(_int(pos.get(k), 0, m) for k, m in (("x", 65535), ("y", 65535), ("z", 15))):
        raise CatalogError(f"{path}: invalid position")
    contract = q.get("lab_contract")
    if not isinstance(contract, dict):
        raise CatalogError(f"{path}: missing lab contract; keep unverified quests in discovery")
    if any(not isinstance(contract.get(k), str) or not SHA256.fullmatch(contract[k])
           for k in ("world_sha256", "spawn_xml_sha256", "npc_lua_sha256")):
        raise CatalogError(f"{path}: invalid lab revision")
    guards = contract.get("guards", [])
    if (not isinstance(guards, list) or any(g not in ("fresh_character", "tutorial_chest_50080_not_claimed") for g in guards)
            or contract.get("coverage", "pilot") not in ("pilot", "full_quest")):
        raise CatalogError(f"{path}: unsupported guard or coverage")
    milestones = contract.get("milestones")
    if not isinstance(milestones, dict) or not milestones or not _label(contract.get("quest_kv")):
        raise CatalogError(f"{path}: missing evidence contract")
    for key, row in milestones.items():
        if (not _token(key) or not isinstance(row, dict) or not _int(row.get("before"), 0, 65535)
                or not _int(row.get("after"), row["before"] + 1, 65535) or not _label(row.get("dialogue_hint"))):
            raise CatalogError(f"{path}: invalid milestone")
    criteria = q.get("completion_criteria")
    if not isinstance(criteria, list) or len(criteria) != len(milestones) or any(
            not isinstance(k, str) or k not in milestones for k in criteria) or len(set(criteria)) != len(criteria):
        raise CatalogError(f"{path}: invalid milestone order")
    return q


def load_catalog(root=ROOT):
    root = Path(root)
    result = {}
    paths = sorted(root.glob("*/v1/index.json"))
    if not paths:
        raise CatalogError("no mission catalog")
    for path in paths:
        area = path.parent.parent.name
        batch = _read(path)
        if (not isinstance(batch, dict) or not _token(area) or batch.get("area") != area
                or batch.get("catalog") != area or type(batch.get("version")) is not int or batch["version"] != 1
                or batch.get("client_version") != TARGET or batch.get("client_version_ceiling") != TARGET
                or not isinstance(batch.get("quests"), list)):
            raise CatalogError(f"{area}: invalid 8.60 regional catalog")
        for entry in batch["quests"]:
            quest = _validate_quest(entry, area)
            if quest["id"] in result:
                raise CatalogError("duplicate quest ID")
            result[quest["id"]] = dict(quest, area=area)
    return result


def wiki_backlog(root):
    """Project reference titles only; this batch is never loaded as executable quests."""
    path = Path(root) / "discovery" / "tibiawiki-reference-860.json"
    if not path.is_file():
        return None
    try:
        dataset = _read(path)
        if not isinstance(dataset, dict) or dataset.get("target") != TARGET or dataset.get("schema_version") != 1:
            raise CatalogError("invalid Wiki reference batch")
        entries = dataset.get("entries")
        if not isinstance(entries, list) or len(entries) > 5000:
            raise CatalogError("bad Wiki reference count")
        result = {"historical": [], "unknown": [], "excluded_count": 0}
        seen = set()
        for row in entries:
            if not isinstance(row, dict) or not _int(row.get("article_id"), 1, 2**31 - 1) or not _label(row.get("title")):
                raise CatalogError("invalid Wiki entry")
            if row["article_id"] in seen:
                raise CatalogError("duplicate Wiki article")
            seen.add(row["article_id"])
            kind = row.get("classification")
            if kind == "EXCLUDED_POST_860":
                result["excluded_count"] += 1
                continue
            if kind not in ("HISTORICAL_REFERENCE", "UNKNOWN_HISTORY"):
                raise CatalogError("invalid Wiki classification")
            key = "historical" if kind == "HISTORICAL_REFERENCE" else "unknown"
            result[key].append({"id": row["article_id"], "title": row["title"]})
        return result
    except (OSError, ValueError, RecursionError):
        return {"error": "wiki_backlog_unavailable"}


def public_catalog(root=ROOT):
    from bot.quest_runs import summarize_quest

    quests = load_catalog(root)
    discovery = Path(root) / "discovery" / "lab-global-860.json"
    pending = []
    if discovery.is_file():
        scan = _read(discovery)
        if not isinstance(scan, dict) or scan.get("target") != TARGET or not isinstance(scan.get("candidates"), list):
            raise CatalogError("invalid discovery inventory")
        for row in scan["candidates"]:
            if not isinstance(row, dict) or not _label(row.get("name")) or not _label(row.get("source")):
                raise CatalogError("invalid discovery entry")
            pending.append({"name": row["name"], "source": row["source"]})
    return {
        "target": TARGET, "mode": "READ_ONLY",
        "quests": [
            {k: q[k] for k in ("id", "name", "area", "npc_name", "start_position")}
            | summarize_quest(q)
            | {"wiki_verified": q.get("verified_against_wiki") is True and q.get("wiki_version_uncertain") is False,
               "scope_sha256": q["lab_contract"]["world_sha256"]}
            | {"milestones": [{"id": key, **q["lab_contract"]["milestones"][key]}
                              for key in q["completion_criteria"]]}
            for q in quests.values()
        ],
        "discovery": pending,
        "wiki_reference": wiki_backlog(root),
    }

