"""Index local datapack evidence. Names linked from MCP are references, never 8.60 proof."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET

from bot.quest_catalog import ROOT, TARGET

QUEST_KV = re.compile(r':questKV\(\s*["\']([a-zA-Z0-9_-]{1,120})["\']\s*\)')
REGISTRATION = re.compile(r'(?:Game\.createQuest\(\s*["\']([^"\'\r\n]+)["\']|:registerQuest\()')


def normalized(value):
    text = unicodedata.normalize("NFKD", value.casefold())
    tokens = re.findall(r"[a-z0-9]+", text)
    if tokens[-1:] == ["quest"]:
        tokens.pop()
    return " ".join(tokens)


def build_inventory(data, wiki=None):
    data = Path(data)
    xml = data / "XML" / "quests.xml"
    # Do not substitute a different host, repository, or arbitrary tree.
    xml_root = ET.parse(xml).getroot()
    if xml_root.tag != "quests":
        raise ValueError("Not a TFS quest registry")
    indexes = defaultdict(list)
    for row in wiki or []:
        indexes[normalized(row["title"])].append(row["articleId"])
    candidates = []
    excluded_examples = []
    for q in xml_root.findall("quest"):
        name = q.attrib["name"]
        if name.casefold().startswith("example quest"):
            excluded_examples.append(name)
            continue
        candidates.append({"name": name, "source": "TFS_XML",
                           "missions": [m.attrib["name"] for m in q.findall("mission")]})
    found = defaultdict(set)
    registrations = defaultdict(set)
    quest_scripts = []
    for area in ("scripts", "npc", "lib", "events", "startup"):
        for path in sorted((data / area).rglob("*.lua")):
            rel = path.relative_to(data).as_posix()
            src = path.read_text(encoding="utf-8-sig", errors="replace")
            if rel.startswith("scripts/quests/") and path.name != "load_xml_quests.lua":
                quest_scripts.append(rel)
            for key in QUEST_KV.findall(src):
                found[key].add(rel)
            for name in REGISTRATION.findall(src):
                if name:
                    registrations[name].add(rel)
    for key, paths in sorted(found.items()):
        candidates.append({"name": key, "source": "TFS_LUA_KV", "files": sorted(paths)})
    for name, paths in sorted(registrations.items()):
        candidates.append({"name": name, "source": "TFS_LUA_REGISTRATION", "files": sorted(paths)})
    for row in candidates:
        row["wiki_reference_ids"] = sorted(set(indexes[normalized(row["name"])]))
        row["status"] = "NEEDS_860_REVIEW"
    return {
        "target": TARGET, "schema_version": 1, "candidates": candidates,
        "excluded_examples": excluded_examples, "quest_script_files": quest_scripts,
        "wiki_candidates_scanned": len(wiki or []),
        "coverage": "XML registry and literal Lua symbols, not a complete inventory of live quest behavior.",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lab-data", required=True, type=Path)
    p.add_argument("--wiki-stdin", action="store_true")
    a = p.parse_args()
    import sys
    wiki = json.load(sys.stdin) if a.wiki_stdin else []
    output = ROOT / "discovery" / "lab-global-860.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(build_inventory(a.lab_data, wiki), ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

