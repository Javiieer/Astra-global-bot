# Campaña 8.60: de Rookgaard a Thais

**Personaje:** Rook Campaign Scout. **Checkpoint real:** templo de Rookgaard (32097,32220,7), con Cipfried comprobado. La ruta no altera XP, vocación ni ciudad por comandos administrativos. Los tramos de navegación son candidatos estáticos del OTBM, no pruebas en vivo.

## 1. Salir de Rookgaard y llegar a Thais

| Tramo | Qué hará el scout | Qué cuenta como verificado |
|---|---|---|
| Templo → caza → templo | Elegir una ruta con criaturas vistas de verdad y salida comprobada. Medir XP/minuto y daño antes de repetir. Validar equipo inicial con misiones cortas solo si el cofre y el requisito existen en el lab. | XP aumenta en Astra, HP no cae por debajo del límite, se confirma el regreso. El primer respawn no dio XP; queda como prueba fallida, no como ruta de farmeo. |
| Templo → Oráculo | Al observar nivel 8, dejar de cazar y salir hacia la Academia. El Oráculo local está en (32104,32190,6) y admite niveles 8–9, sin vocación y con residencia en Rookgaard. | Respuesta del NPC, confirmación de viaje y llegada a Island of Destiny, cuyo templo del mapa está en (32091,32027,7). |
| Isla → entrenador → Kurt | Usar Knight Hykrion (32089,31992,7) como opción inicial con arma de melee. La elección es permanente: confirmar explícitamente el perfil antes de elegir. Registrar vocación antes y después. | Vocación confirmada por el juego y persistente al reconectar. |
| Kurt → Thais | En Captain Kurt (32097,31964,6), solicitar Thais y confirmar. El Lua local exige vocación y no llevar más de 1,000 de oro. | Llegada al puerto de Thais (32310,32210,6), ciudad natal Thais, equipo intacto y comprobación tras reconectar. |

No se repite el tutorial. No se compran suministros o se reclama un cofre si el estado real no cuadra. Si un tramo falla, guardar el punto y clasificar si es mapa, NPC, personaje, cliente o datos.

## 2. Thais: ruta urbana y primera salida

1. **Puerto → Guide Luke → depósito.** Confirmar llegada, reconocer a Captain Bluebear, hablar con Luke (32319,32208,6) y verificar el depósito señalado por su Lua en (32321,32212,7). Guardar un objeto no esencial, cerrar/reabrir y recuperarlo si el entorno dispone de un objeto de prueba válido.
2. **Banco → templo.** Suzy (32321,32258,7) es la ruta principal porque el OTBM conecta con su banco desde el depósito. Naji (32342,32228,7) queda como alternativa pendiente: el marcador y el spawn no prueban que el acceso interno sea caminable. Verificar por separado diálogo y saldo antes/después si hay oro suficiente. Ir al templo (32369,32241,7), observar a Quentin (32369,32240,7) y guardar la ruta de regreso.
3. **Suministros → equipo → depósito → puerto.** Revisar ofertas con Gorn (32377,32200,7) y Sam (32361,32198,7); contrastar precio, capacidad, arma/vocación y presupuesto antes de comprar. Cerrar el circuito pasando por el depósito y el puerto. Si un NPC deambula, localizarlo en vivo; el XML solo da el spawn.
4. **Primera misión candidata: Battle Axe Quest.** El MCP la ubica en alcantarillas de Thais y la recomienda para nivel 8. Antes de ejecutarla, identificar escalera, salida de regreso y cofre/recompensa real en este datapack. Si el cofre no existe o el arma no mejora el equipo, conservar ese resultado y volver al templo. No confundir la oferta de Sam con la recompensa.
5. **Después:** Dead Archer se propone para nivel 15, y Ghoul Room para nivel 20 según el MCP. Son candidatos, no pasos obligatorios ni verificados históricamente para este mapa. Elegir el siguiente tramo por XP útil, daño y retorno, no solo por distancia.

**Archivos:** el mapa de pasos está en content/quests/thais/v1/navigation-860.plan.json. El generador conserva hashes del OTBM, los ítems y los spawns del lab. Cada tramo diferencia STATIC_CANDIDATE, NO_STATIC_ROUTE y BLOCKED_PREDECESSOR. El archivo no activa el bot ni cambia el catálogo de misiones.

**Fuentes de la campaña:** OTBM, XML y Lua del lab para posiciones y reglas; TibiaWiki MCP, artículos 2830, 2732 y 3768, para el orden tentativo de misiones. El MCP moderno no acredita por sí mismo la compatibilidad 8.60. Validar en Astra antes de marcar en verde.