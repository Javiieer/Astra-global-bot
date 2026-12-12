"""Resolve a quest name to a reviewed 8.60 lab mode, never to arbitrary shell input."""
import argparse
import difflib
import json
from pathlib import Path
import subprocess
import shutil
import sys
from bot.quest_inventory import normalized
from bot.quest_catalog import ROOT
from bot.field_quest import REWARDS

MODES = {
    "The Beginning": (["-FreshCampaign", "-FullTutorialToBridge", "-FromPosition", "31976,32277,7",
                       "-LightProfile", "-LabLowRam500", "-NewScout"], "playa a puente"),
    "Black Bert": (["-BlackBert"], "comercio de Blood Crystal y suministros"),
    "Blood Brothers": (["-BloodCrystal"], "solo Mission 05, seis casos de diálogo"),
}
ALIASES = {"tutorial": "The Beginning", "santiago": "The Beginning",
           "blood crystal": "Blood Brothers", "blood brothers mission 05": "Blood Brothers"}
for slug in REWARDS:
    MODES[slug.replace("-", " ").title() + " Quest"] = (["-FieldQuest", slug], "templo, cofre, segundo intento y regreso")


def main():
    if "--offline" in sys.argv[1:]:
        from bot.quest_planner import main as offline
        return offline([arg for arg in sys.argv[1:] if arg != "--offline"])
    parser = argparse.ArgumentParser(epilog="Use --offline --help for the local planner (never launches Astra).")
    parser.add_argument("name", nargs="?")
    parser.add_argument("--plan", action="store_true", help="Generar y comprobar el plan sin entrar")
    parser.add_argument("--visible", action="store_true")
    parser.add_argument("--empty", action="store_true", help="Salir del templo sin comida ni pociones")
    args = parser.parse_args()
    for title, (_, scope) in MODES.items():
        print(f"{title} — {scope}", flush=True)
    key = normalized(args.name or input("Nombre de la quest > "))
    names = {normalized(n): n for n in MODES}
    title = {**names, **ALIASES}.get(key)
    if not title:
        catalog = json.loads((ROOT / "discovery/lab-global-860.json").read_text("utf-8"))
        hits = [r for r in catalog["candidates"] if normalized(r["name"]) == key]
        print(json.dumps({"status": "NEEDS_PLAN" if hits else "UNKNOWN_NAME", "matches": hits,
                          "suggestions": [names[n] for n in difflib.get_close_matches(key, names)]},
                         ensure_ascii=False, indent=2))
        return 2
    options, scope = MODES[title]
    if args.empty:
        if options[0] != "-FieldQuest":
            parser.error("--empty solo aplica a los dos cofres de Rookgaard")
        options = [*options, "-EmptySupplies"]
    print(f"Encargo {title} — {scope}", flush=True)
    root = Path(__file__).resolve().parents[1]
    command = [shutil.which("pwsh.exe") or "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
               str(root / "services/lab/santiago-runner.ps1"), *options]
    if args.visible:
        command.append("-VisibleClient")
    if not args.plan:
        command.append("-RunPilot")
    return subprocess.run(command, cwd=root).returncode


if __name__ == "__main__":
    sys.exit(main())
