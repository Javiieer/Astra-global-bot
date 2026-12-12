# Santiago: primer avance de The Beginning (LAB 8.60)

El spawn XML es (32032, 32273, 6); el NPC puede moverse alrededor. El
templo del personaje no es el spawn de Santiago. Fuentes y hashes en
el contrato de content/quests/rookgaard/v1/index.json.

Prueba manual, con un personaje nuevo del laboratorio, sin haber abierto el
cofre 50080, sin GM y sin editar storages ni Lua:

1. Frente a Santiago, registrar el estado previo del diario (ausente = 0).
2. Saludar. Esperar diario 0 -> 1.
3. Aceptar una vez; llega la indicación del cofre y el diario sigue en 1.
4. Confirmar otra vez. Esperar diario 1 -> 2. Detener aquí, antes de abrir el cofre.
5. Guardar evidencia con personaje, sesión y revisión. Si solo se observa el
   diálogo y no el diario, registrar BLOCKED para validación del diario.

El Lua usa el KV quests/the-beginning/santiago, clave journal. No se encontró
una entrada The Beginning en data/XML/quests.xml de esta copia; falta validar
si Astra muestra ese estado por otra vía. El lector del bot todavía no
recoge ese KV en vivo. No confundir el modal con progreso confirmado,
ni el contrato con integración o ejecución autónoma. El evaluador Python
solo compara lecturas confiables de la misma sesión/revisión; no controla el juego.

Pruebas: python -B -m unittest discover -s tests -p test_quest_evidence.py
Estado: datapack inspeccionado; LIVE NOT RUN.
