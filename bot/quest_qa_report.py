"""Local 8.60 mission review; the file is data, never executed as instructions."""
import argparse
from datetime import UTC, datetime
from pathlib import Path
import re

from bot.quest_catalog import public_catalog

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "qa-reports" / "QA-MISIONES-8.60.md"
LABELS = {"green": "🟢 Verificada", "gray": "⚪ No verificada", "red": "🔴 Falló"}


def verdict(status, wiki_verified=False):
    if status == "FAILED":
        return "red"
    return "green" if status == "COMPLETE" and wiki_verified else "gray"


def cell(value):
    return re.sub(r"[\r\n]+", " ", str(value)).replace("&", "&amp;").replace(
        "<", "&lt;").replace(">", "&gt;").replace("|", "\\|")


def render(catalog, timestamp):
    missions = catalog["quests"]
    wiki = catalog.get("wiki_reference") or {}
    lines = [
        "# QA de misiones · Global 8.60", "", f"Actualizado: {timestamp} UTC.", "",
        "🟢 Completa en el lab y contrastada con una referencia histórica de TibiaWiki.",
        "⚪ Sin correr, parcial, bloqueada o sin respaldo histórico.",
        "🔴 El lab observó un resultado distinto del esperado con evidencia válida.", "",
        "| Misión | Resultado | TibiaWiki 8.60 | Evidencia o pendiente |",
        "|---|---|---|---|",
    ]
    for q in missions:
        color = verdict(q["status"], q["wiki_verified"])
        detail = q.get("detail") or ("El piloto previo solo confirmó 93 pasos y diálogo; falta verificar el diario, el cofre y la persistencia."
                                     if q["id"] == "the_beginning_v1" else "Sin evidencia válida de juego.")
        if q.get("last_attempt"):
            detail += " Última corrida: " + q["last_attempt"]
        lines.append("| " + " | ".join(map(cell, (q["name"], LABELS[color],
                     "Validada" if q["wiki_verified"] else "Pendiente", detail))) + " |")
    lines.extend(["", "## Incidencias para corregir", ""])
    failures = [q for q in missions if verdict(q["status"], q["wiki_verified"]) == "red"]
    if not failures:
        lines.append("No hay fallas confirmadas. Esto no significa que todas las misiones funcionen.")
    for q in failures:
        lines.extend([f"### {cell(q['name'])}", "", f"- Esperado y observado: {cell(q['detail'])}",
                      f"- Contrato: {cell(q['id'])}; mapa: `{cell(q['scope_sha256'])}`.",
                      "- Reproducir en una rama local del lab con un personaje limpio; corregir el código y repetir el tramo.",
                      "- No editar evidencia ni pintar de verde por el solo hecho de aplicar un parche.", ""])
    lines.extend(["", "## Inventario por preparar", "",
                  f"- {len(catalog['discovery'])} candidatos del datapack, sin prueba automática.",
                  f"- {len(wiki.get('historical', []))} referencias históricas de TibiaWiki; "
                  f"{len(wiki.get('unknown', []))} por fechar; {wiki.get('excluded_count', 0)} excluidas por ser posteriores a 8.60."])
    for row in catalog["discovery"]:
        lines.append(f"- ⚪ {cell(row['name'])}: candidato; falta contrato y prueba.")
    return "\n".join(lines) + "\n"


def write_report(catalog=None, path=OUTPUT):
    catalog = public_catalog() if catalog is None else catalog
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(render(catalog, datetime.now(UTC).strftime("%Y-%m-%d %H:%M")),
                   encoding="utf-8")
    tmp.replace(path)


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.parse_args()
    write_report()
    print(OUTPUT)


if __name__ == "__main__":
    main()
