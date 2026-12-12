# Autonomía del scout de QA

## 1. Índice estático del mundo

Desde la raíz del bot con Python 3.11 o superior, sin iniciar TFS, Astra ni NVIDIA:

    python -B -m bot.world_snapshot build
    python -B -m bot.world_snapshot status
    python -B -m bot.world_snapshot tile --pos 32396 32225 7

El comando lee data/world/OTMap-ClientID.otbm, los XML de spawns y casas de esa carpeta y data/items/items.otb e items.xml. Usa el laboratorio en ../../runtime-local/mariadb-lab/tfs-run/data. Para otra instalación indicar --data y --output con una ruta .sqlite distinta por mapa.

El archivo ../../runtime-local/world-860.sqlite se genera fuera del repositorio. Si cambia cualquiera de las cinco fuentes, status y tile rechazan la copia antigua. Ejecutar build de nuevo. Se comprueba la integridad y se sustituye el índice al terminar. La reconstrucción es completa.

Cada fila de sectors guarda un bloque comprimido de 16 × 16 por piso. bot.world_snapshot.sector devuelve las coordenadas y sus objetos de superficie, sin confundir contenido de cofres con obstáculos. Los atributos se guardan como pares de posición en la pila y bytes hexadecimales. La tabla spawns identifica ubicaciones declaradas, no observaciones en vivo. Las tablas houses e items contienen el catálogo estático.

El terreno ground es candidato. Las casillas ausentes se consideran sin verificar. Los atributos pendientes de interpretar, cambios de piso y accesos requieren revisión antes de navegar. No hay pruebas de juego en esta fase.

## Fases siguientes

2. Extraer conexiones y requisitos del mapa y scripts. Planificar ida y vuelta entre sectores en pruebas offline.
3. Guardar evidencias por versión de mapa y distinguir hipótesis de recorridos confirmados.
4. Validar decisiones de supervivencia, inventario y reposición mediante simulaciones.
5. Convertir quests en objetivos y condiciones de éxito verificables.
6. Traducir solicitudes de Nemotron a planes limitados y validados localmente.
7. Clasificar bloqueos del juego, del bot y del entorno con evidencia reproducible.
8. Coordinar scouts en pruebas cooperativas de laboratorio.
9. Ejecutar regresiones en Astra cuando se habilite esa etapa.

## Pruebas offline

    python -B tests/test_world_index.py
    python -B -m unittest discover -s tests -p test_world_snapshot.py

## Resultado local del 12 de diciembre de 2026

OTBM SHA-256 e28aca8065b44d8910c9fb20790d2ef5b54590c1ab2cd1985a576967a3dbfc4a. SQLite íntegro, 165658624 bytes. Se indexaron 9684188 casillas en 54842 sectores de 16 pisos. Quedaron 159 con terreno indeterminado. Aparecen 20518 cambios de piso, 9043 puertas y 994 teletransportes. El XML registra 681 apariciones de NPC, 42996 de monstruos y 1049 casas.

Ocho pruebas previas y tres nuevas aprobadas. Se contrastaron terreno y pila de IDs de 53555 casillas con terrain_lab.read_region en x=31976..32400, y=32204..32277, z=6..8, sin diferencias. Ambos lectores comparten el clasificador. Santiago figura en (32032,32273,6). La puerta de (32396,32225,7) contiene 409 y 1632 con atributo 04e903. Pendiente interpretar requisitos y comprobar el cruce en otra fase.

## 2. Navegación offline del Global

El planificador lee el índice de fase 1 en modo de solo lectura. Comprueba los cinco archivos de origen y ocho scripts Lua del laboratorio. Si cambian las reglas se requiere revisar RULES en bot/world_routes.py. Los reportes registran las huellas, el perfil, las casillas de entrada, el destino previsto y los requisitos. PLAN_ONLY y NOT_RUN indican que no hay observación de Astra.

    python -B -m bot.world_routes --start 32369 32241 7 --goal 32335 31794 7 --radius 1 --round-trip --rope --full
    python -B -m bot.world_routes --start 32043 32221 7
    python -B -m bot.world_connections > ../../runtime-local/connections-860.jsonl
    python -B -m unittest discover -s tests -p test_world_routes.py

Sin --full se muestran solo las acciones especiales y el total. Usar --key 6010, --level 100 o --rope para declarar recursos hipotéticos. --avoid X Y Z excluye una casilla y admite repetición. --radius 1 permite terminar cerca de un NPC, sin comprobar línea de visión. La vuelta se calcula desde la llegada efectiva del plan de ida.

El buscador prioriza cercanía al destino y coste acumulado. Limita la caché a 96 sectores y las expansiones a 100000 por tramo. No garantiza el camino más corto. Los motivos de frontera son ejemplos encontrados durante la búsqueda, no demuestran por sí solos por qué una ruta es imposible. Quedan fuera el transporte por diálogo, reglas de quest sin revisar, cambios de estado durante el viaje, casillas privadas y desembarcos ambiguos. Las subidas por uso consideran únicamente la salida sur preferida. Un portal sin destino explícito sigue pendiente de revisar en scripts.

### Resultados offline del 12 de diciembre de 2026

Perfil hipotético de nivel 1 con cuerda y sin llaves. Se examinaron 33602 posiciones especiales. Hay 20297 candidatas y 13305 sin verificar para ese perfil. Las candidatas incluyen 16474 cambios de piso, 334 portales, 898 puertas, 1430 subidas y 93 bajadas por uso, y 1068 puntos de cuerda. No implican accesibilidad desde un origen concreto.

| Desde | Objetivo | Radio | Ida | Vuelta |
|---|---|---:|---:|---:|
| 32396 32226 7 | 32396 32224 7 (Xodet) | 0 | 2 | 2 |
| 32097 32220 7 | 32104 32190 6 (The Oracle) | 1 | 45 | 43 |
| 32369 32241 7 | 32310 32210 6 (Captain Bluebear) | 1 | 95 | 134 |
| 32369 32241 7 | 32335 31794 7 (Cornelia, Carlin) | 1 | 1245 | 1235 |

Se verificó continuidad de los ocho tramos y regreso al origen. Los JSON locales route-xodet, route-oracle, route-bluebear y route-carlin están en runtime-local. La excepción de Xodet depende del script de forja del laboratorio. Los demás cruces con AID 1001 se reservan para investigación. El portal 32043 32221 7 tiene destino nulo en OTBM. Ninguno de estos resultados es una regresión confirmada.

## 3. Memoria de experiencias

La base ../../runtime-local/scout-memory-860.sqlite permanece fuera de Git. La sesión continua se importa al cerrar el diario con --stopped, después de comprobar la secuencia completa del log contra scout-global-evidence.sqlite. Para consultar el resumen o repetir la importación desde la raíz del bot:

    python -B -m bot.world_memory
    python -B -m bot.world_memory --session ../../runtime-local/santiago-runner-860/continuous-session.json
    python -B -m bot.world_memory --plans ../../runtime-local/route-oracle.json
    python -B -m unittest discover -s tests -p test_world_memory.py

- plans y predicted guardan hipótesis con las huellas de las fuentes y el perfil. world_routes las guarda antes de resumir la salida. --no-memory desactiva lectura y escritura. Para importar JSON de una ruta se requiere --full.
- history identifica cada evento por corrida y número de secuencia. Conserva SHA-256 del mapa, scout si se conoce, origen, destino, posición observada, motivo y huella del evento. El registro anterior al cambio carece del nombre del scout. La corrida vincula la evidencia con el diario y log originales.
- Solo EDGE_OBSERVED con contador, continuidad, posición final y adyacencia correctos en el mismo piso permite preferir una dirección al desempatar. No concede permisos ni añade accesos. La memoria de otra versión del OTBM no influye. Una espera, salto, discrepancia o EDGE_BLOCKED no acredita una pared ni un fallo del servidor.
- Ocho movimientos alternados consecutivos entre dos casillas de una misma sesión disparan una alerta. Se excluyen las dos direcciones de las preferencias sin borrar evidencia. El detector funciona sobre sesiones importadas. No interrumpe al cliente en vivo.
- La política actual lee hasta 50000 direcciones distintas y solo aplica a caminar. Quedan fuera los cambios de piso observados, requisitos de quests, comercio, combate y recompensas. El planificador vuelve a comprobar el mapa y las reglas de fase 2.

### Evidencia histórica de QA

Se cotejaron 6127 eventos de una sesión con SHA-256 de mapa coincidente. Se registraron 5986 movimientos observados, 53 direcciones únicas y 38 esperas sin confirmación. La secuencia alternó 5935 veces entre (32096,32215,7) y (32097,32215,7). Revisar el piloto antes de otra prueba de campo. La causa sigue sin confirmar. Otras dos corridas no tenían metadatos de mapa vinculados y no se incorporaron.

Los cuatro planes de fase 2 suman 2801 pasos previstos. No se contaron como observaciones. El tramo (32092,32202,7) a (32091,32202,7) recibió historical_walk=true conservando NOT_RUN en el nuevo cálculo. Integridad SQLite correcta. Pasaron 15 pruebas de unittest y las 8 del lector anterior. La sintaxis del lanzador PowerShell fue revisada sin ejecutarlo. No se abrió Astra.

## 4. Supervivencia y economía offline

    python -B -m unittest discover -s tests -p test_survival.py
    python -B -m bot.survival_lab

La política bot/survival.py recibe una observación State por tick y devuelve una decisión. Conservar una instancia de Survival por scout y sesión. La bolsa visible, los artículos reservados, hambre, posición, enemigos, capacidad en centésimas de onza y oro son datos del escenario. Los resultados se guardan en ../../runtime-local/survival-860.json como SIMULATED. No se escriben en el historial de pasos reales.

Se prioriza salud, retirada si el riesgo lo exige, maná bajo 30 %, comida y reposición. No se consumen las reservas indicadas ni carne o pescado del tutorial. Se espera confirmación del consumo y la mejora de HP o MP. Una compra exige el incremento exacto de existencias y la reducción exacta de oro. Tras 2200 ms sin confirmación se suspende la repetición automática. Las compras tienen intervalo mínimo de 750 ms. La capacidad de espacios se calcula conservadoramente por unidad.

El combate simulado solo contempla una rata identificada como obstáculo, con salud suficiente, pérdida de hasta 7 HP y menos de 8 segundos. Otros encuentros provocan retirada. La ruta de escape requiere un refugio especificado y posiciones conocidas para evitar. No se ha implementado combate general ni se estima el movimiento futuro de los monstruos.

Los precios se leen de los scripts locales de Lily, Norma, Xodet y Frodo y se contrastan con límites. Los pesos proceden de items.xml. La poción 7643 se reserva para vocaciones 4 y 8 desde nivel 130 según potions.lua. Si falta presupuesto o capacidad se considera la 266 en Thais. El planificador busca primero una posición cercana al NPC y, cuando hay una mesa, admite un punto de atención candidato al otro lado. Falta confirmar diálogo y comercio en Astra.

| Perfil simulado | Artículos | Gasto | Reserva | Pasos con vuelta |
|---|---|---:|---:|---:|
| Rookgaard nivel 1 | 2 pociones pequeñas y 3 panes | 49 gp | 20 gp | 204 |
| Thais sorcerer nivel 15 | 2 pociones de salud, 3 de maná y 3 carnes | 283 gp | 100 gp | 186 |
| Thais knight nivel 130 | 2 ultimate health, 3 de maná y 3 carnes | 941 gp | 100 gp | 186 |

Las tres simulaciones regresaron al origen y conservaron su reserva. Una amenaza simulada de dos ratas produjo una vuelta alternativa de 10 pasos sin pisar la casilla ocupada. Pasaron 13 pruebas específicas y 23 anteriores. Queda pendiente conectar y validar esta política con el módulo Lua en vivo. No se modificó el cliente, el mapa ni el servidor.

## 5. Planificación por nombre sin ejecutar Astra

Usar siempre --offline con quest_by_name para este modo. Sin esa opción se conserva el lanzador anterior. También se puede invocar directamente el módulo quest_planner, que solo planifica.

    python -B -m bot.quest_by_name --offline "Short Sword Quest"
    python -B -m bot.quest_planner "Espada corta" --empty --gold 69 --reserve 20
    python -B -m bot.quest_planner "Studded Legs Quest" --rope
    python -B -m bot.quest_planner --all --rope
    python -B -m unittest discover -s tests -p test_quest_planner.py

Los JSON se guardan en ../../runtime-local/quest-plans. batch-860.json resume el último lote. El índice de contenedores quest-chests-860.json se reconstruye al cambiar el SHA-256 del mapa. Se cotejan los UID, posición, recipiente, contenido directo y objetos dentro de la bolsa contra los scripts de la instancia de QA. El plan registra el inventario inicial supuesto, las condiciones de aceptación, el segundo intento sin duplicación, el recorrido y en su caso la entrega al NPC.

| Plan | Objetivo | Pasos calculados |
|---|---|---:|
| Student Book | Libro 7879 | 70 |
| Combat Knife | Objeto 3292 | 166 |
| Rapier | Objeto 3272 | 286 |
| Short Sword | Entregar el libro 2821 a Amber y recibir 3294 | 440 |
| Studded Legs | Cuatro usos de cuerda, entregar 2984 a Lee’Delle y recibir 3362 | 636 |
| Present | Abrir mochila 2854, entregar caja 2856 a Seymour y recibir 3374 | 675 |
| Rookgaard Torch | Antorcha 2920 | 154 |
| The Beginning | Playa, Santiago, bolsa con abrigo y regreso al NPC. Diario 0 a 3 | 88 |

El lote usa una cuerda declarada, dos pociones pequeñas y tres panes en las salidas del templo. La playa comienza sin equipo. Con --empty se simula el suministro previo por separado. La capacidad libre se expresa en centésimas de onza. Se reserva espacio para el canje antes de retirar el objeto entregado. Se desconoce el estado real de los storages, la disponibilidad de acceso premium y el diálogo frente al mostrador hasta que se pruebe en el cliente.

Los planes son candidatos estáticos del laboratorio, no certificación histórica ni misiones completadas. Los nombres de referencia sin contrato devuelven NEEDS_PLAN. Las exclusiones conocidas posteriores a 8.60 se rechazan. Los errores de requisitos, scripts o rutas deben revisarse antes de un piloto. No se crean observaciones reales a partir de simulaciones.

Validación offline con 6 pruebas de planificación y 36 anteriores. Se verificaron 8 itinerarios, 2515 pasos y los límites de cuerda, capacidad, reserva, recompensas y no ejecución del cliente.
