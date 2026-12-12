# OTBM y XML — Parámetros de pareo y hashes (laboratorio 8.60)

> Documenta qué archivos OTBM y XML van juntos, registra su hash SHA-256 y
> advierte: **la QA previa para un hash distinto NO es válida para este hash.**
> Los hashes se verificaron contra `runtime-local/map-checksums.sha256`.

## 1. Parámetros de pareo (otbm ↔ xml)

| OTBM | SHA-256 | XML acompañante | SHA-256 XML | Notas |
|---|---|---|---|---|
| `data/world/OTMap-ClientID.otbm` | `E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A` | `data/world/OTMap-house.xml` | `179C0D8CD98B9FCBFFF108A43D8D38ED4B8210B3AA2EDBC48528C85BF5410F07` | Mapa ClientID (8.60) — casas |
| `data/world/OTMap-ClientID.otbm` | `E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A` | `data/world/OTMap-spawn.xml` | `58835F3D747BEEECADEEDBD667257CBA5C7166F9E9547E69FA0A35CC8B735893` | Mapa ClientID (8.60) — spawns |
| `data/world/world.otbm` | `324C52B909C6924D57A84EA40796056143ED9808A0884CD4E46725379B815788` | `data/world/world-house.xml` | `EAD01870DA72BE70E341DF3736EC328D0795D30120E6E0309DAE62904B2B603F` | Mapa world — casas |
| `data/world/world.otbm` | `324C52B909C6924D57A84EA40796056143ED9808A0884CD4E46725379B815788` | `data/world/world-spawn.xml` | `B250138D412C3653472221489A43B3FE920E9A48DBAF3E2E6524E902F9176C81` | Mapa world — spawns |

## 2. Archivos item-ids.tsv (referencia, no parte del pareo principal)

| Archivo | SHA-256 | Notas |
|---|---|---|
| `data/world/OTMap-ClientID.otbm.item-ids.tsv` | pendiente | Referencia de IDs de ítems ClientID |
| `data/world/OTMap.otbm.item-ids.tsv` | pendiente | Referencia de IDs de ítems world |

## 3. Regla de oro para QA

> **Un hash de OTBM distinta invalida cualquier QA previa.** Si el OTBM se reemplaza por un archivo con SHA-256 diferente, los resultados de pruebas anteriores (Rookgaard, quests, paths del bot, etc.) no son válidos para el nuevo mapa. Debe reejecutarse la validación de línea de base en `docs/BASELINE.md`.

## 4. Archivo de referencia

| Archivo | Contenido |
|---|---|
| `runtime-local/map-checksums.sha256` | `E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A  OTMap-ClientID.otbm` <br> `324C52B909C6924D57A84EA40796056143ED9808A0884CD4E46725379B815788  world.otbm` |

## 5. Ubicación de los archivos

Todos bajo `runtime-local/tfs-lab/data/world/` (fuera de Git, solo lectura):

```
runtime-local/tfs-lab/data/world/
├── OTMap-ClientID.otbm        (98,077,262 bytes)
├── OTMap-ClientID.otbm.item-ids.tsv  (95,230 bytes)
├── OTMap-house.xml            (131,809 bytes)
├── OTMap-spawn.xml            (4,823,438 bytes)
├── OTMap.otbm.item-ids.tsv    (96,934 bytes)
├── world-house.xml            (7,502 bytes)
├── world-spawn.xml            (81,143 bytes)
└── world.otbm                 (4,295,262 bytes)
```
