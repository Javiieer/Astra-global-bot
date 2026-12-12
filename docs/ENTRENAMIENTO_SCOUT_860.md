# Entrenamiento y memoria del scout 8.60

## Fuentes independientes del MCP

- [CipSoft, análisis de zonas de caza (2009)](https://www.tibia.com/news/?id=951&subtopic=latestnews): importa cuánto tiempo, daño y gasto cuesta conseguir XP y botín. El scout comparará circuitos completos, no solo XP por monstruo.
- [CipSoft, parche de otoño de 2009](https://www.tibia.com/news/?id=1112&subtopic=newsarchive): Rookgaard se abandona en nivel 8 o 9. La [tabla oficial](https://www.tibia.com/library/?subtopic=experiencetable) da 4,200 XP para nivel 8. Desde 160 faltan 4,040 XP; 808 ratas de 5 XP si no hubiera otra fuente. No usar esa extrapolación como ruta de entrenamiento.
- [CipSoft, lanzamiento 8.6 del 30 de junio de 2010](https://www.tibia.com/news/?id=1387&subtopic=newsarchive): límite histórico; no importar mecánicas ni guías modernas sin contrastar.
- [OpenTibia Sentinel MCP, almacén de evidencias](https://github.com/Javiieer/OpenTibia-Sentinel-MCP/blob/e01d1fe/src/neural-memory/store.ts): referencia de alcance por mundo/protocolo, evidencia y niveles de confirmación. No se comparte la base ni se importa el runtime.

## Reglas extraídas del laboratorio, pendientes de prueba en partida

- Cipfried en este datapack: el saludo cura hasta 65 HP cuando el personaje esta por debajo de ese valor. La palabra heal es otra accion y puede curar por encima de 65; no extrapolar esta configuracion a Tibia global sin contrastarla.
- Fish (3578) alimenta por 144 s en el script local; no equivale a 144 HP. Sin vocación, el XML configura 1 HP cada 6 s. El motor pausa esa regeneración en zona de protección. Primera prueba: comprobar que tiene comida, consumirla en un punto sin combate fuera de protección y registrar HP y tiempo reales.
- Rata: 5 XP; rata de cueva: 10; araña: 12; lobo: 18; troll: 20 según los Lua del lab. Más XP nominal no acredita mejor circuito. Probar equipo normal y atacar una criatura a la vez antes de ampliar la caza. No asumir que una poción está en inventario o se vende en Rookgaard.

## Memoria persistente y cómo se usa

SQLite local en data/rookgaard-training.sqlite. Cada registro guarda revisión de mapa y TFS, servidor local/protocolo, identificador de corrida, respawn, XP observada, HP al final, posición, avistamiento y fallo. Reimportar una corrida no la duplica; datos de otro ámbito no cuentan. Se importan automáticamente los informes de la prueba de la villa, incluidos los fallos cuando el runner emite informe.

- 2 corridas incompletas del respawn (32117,32219,8), sin XP atribuida a la caza.
- 1 vuelta confirmada del respawn (32114,32212,8), +5 XP y 101 HP al regresar. Queda como verificada con poco margen, no aprobada para repetir.
- El selector automático evita repetir sitios conocidos sin aprobación. Regla conservadora inicial: tres vueltas consecutivas con evidencia y 115 HP o más al volver. Eso es un umbral elegido para el lab, no una regla de Tibia.

Siguiente entrenamiento: (1) medir curación real; (2) salir con reserva de vida, comprobar una criatura y volver; (3) comparar 3 vueltas y registrar HP mínimo, comida, tiempo y XP/min; (4) pausar al confirmar nivel 8. Por ahora la memoria guarda XP, HP final y regreso; medir HP mínimo, duración útil y consumibles por tramo es una mejora pendiente, no una métrica inventada.
## Secuencia de QA por evidencia (perfil liviano)

1. Recuperacion: comprobar comida real, avanzar cinco casillas al norte del templo hasta (32097,32215,7), comprobar que salio de proteccion, medir HP y volver. Umbral previo a salir de caza: 120 HP. No hay combate previsto.
2. Caza: elegir la siguiente ruta por mapa y memoria, confirmar 120 HP nuevamente en partida, observar monstruo y aumento de XP, volver al templo y guardar evidencia. Sin XP o regreso no inicia el segmento siguiente. Una vuelta no habilita un bucle.
3. Entrenamiento posterior: aprobar una ruta con tres vueltas consecutivas y al menos 115 HP de regreso, medir XP y margen, avanzar hacia 4,200 XP. Validar el paso al continente y Thais como segmentos separados.

Ejecutar desde el clon: pwsh -NoProfile -File services/lab/rookgaard-training-sequence.ps1
El perfil solo afecta al cliente QA dedicado: permite arrancar con 500 MiB libres y detiene Astra si la memoria baja de 500 MiB. No cambia servicios, el cliente habitual ni el piso de 100 HP. Se guarda un informe por segmento y no se reinicia automaticamente tras un fallo.

## Resultados del 11 de diciembre (Astra local)

- Recuperacion verificada: 101 a 119 HP con pescado, y 119 a 120 HP con la alimentacion restante. Regreso confirmado al templo, segunda corrida 7a7d069a5ac6490da8d4b148d88c390d. RAM minima observada del primer intento: 640 MiB.
- Caza 19836c159a65414583841fef1f889960: +15 XP durante la ida (160 a 175) y avistamiento de rata. Se detuvo por vida, no por RAM: 96 HP en (32114,32207,8), sin regreso. RAM minima del tramo: 907 MiB. No repetir ese circuito automaticamente.
- Siguiente paso: sacar al scout de la cueva sin relanzar la caza. Se preparo retirada temprana a 112 HP en el tramo de caza; validada en sintaxis, no en partida. Se conserva el corte de emergencia a menos de 100 HP.

### Retirada interrumpida y traslado administrativo
- Corrida 3a6af2f981734486804449118594e2d1: 83 HP al entrar a la cueva; no se ordeno caminar por estar por debajo de 90 HP.
- Con permiso de Javier, se movio solo a Rook Campaign Scout, desconectado, de (32114,32207,8) al templo (32097,32220,7) en el lab. La base guardaba 56 HP y 175 XP antes; ambos quedaron iguales, y se verifico que los siete registros de inventario no cambiaron.
- No se cuenta como retirada jugando, caza o quest superada. La ruta sigue sin aprobacion y no se inicio otra prueba.

### Curacion por dialogo verificada
- Corrida 7aea1f01c21a453f886865c6165c13c4: 56 HP al inicio, 65 HP con hi, 155/155 HP con heal. Se mantuvieron 175 XP y el templo (32097,32220,7) en zona protegida. Sin pocion automatica ni cambio de base de datos para la curacion.
- Siguiente tramo recomendado: reconocer la superficie y revisar una mejora de equipo (Obi o una mision corta), sin bajar a las cuevas descartadas. No se otorga evidencia de quests ni de una retirada por esta curacion.

### La primera vuelta por el mercado
- Scout salio recuperado del templo y completo 86 pasos sin bajar del piso 7: 25 hasta Obi, 28 de Obi a Tom y 33 de vuelta. Ida y regreso en vivo: aec6078d1ef1434c999c8f7f54c212af.
- Ventana real de Obi: 2 monedas disponibles, daga 5 y espada corta 30. No se compro nada. En los items del lab la daga (8 ataque/6 defensa) no mejora todo respecto al club (7/7); la espada corta (11/11) queda como objetivo.
- Tom confirmo que recibe cuerpos frescos de rata, conejo y lobo. Fue dialogo de comercio, no venta ni quest completada.
- Regreso a la misma casilla del templo con 155 HP y 175 XP. No hubo caza durante la vuelta.

### La academia: el primer encargo fuera del tutorial
- Primer acercamiento (32101,32197,7): la ruta permitio regresar, pero no hubo respuesta. Corrida 74a96de260ff4e0594114af8322f6db2.
- En (32103,32196,7) hubo contacto; pedir mission directamente no funciono mientras Seymour esperaba la respuesta al saludo. Corrida 4d0bdd36bfd5457ab8aa391d2f0a2dc9.
- Caso aprobado en partida 33c865d8062d4fa2896da4032082f5c9: hi, student, mission. Seymour ofrecio 2 monedas por rata fresca. La oferta esta verificada; entrega y pago siguen pendientes. Regreso al templo con 155 HP y 175 XP.
- Proxima prueba de la historia: conservar las 2 monedas, reunir comida en superficie, luego validar una sola entrega de rata fresca con una ruta corta y retirada temprana. No reutilizar la ruta de la cueva que se descarto.
- Equipo en el catalogo local, pendiente de confirmar en partida: casco de cuero 12, escudo de madera 15, armadura de cuero 25 en Dixi. En Obi, espada corta 30 confirmada en vivo. Priorizar una mejora de proteccion con dinero ganado jugando.

### Primera reserva de comida sin gastar oro
- Scout encontro el arbusto de arandanos en (32101,32186,7) a 47 pasos en superficie. Lo uso por la accion normal y guardo tres frutos; evidencia 27b0177fba004ace8e71393f823303db. No uso comida, no gano XP y no compro equipo.
- Regreso inicial incompleto: al oeste se bloqueo (32098,32186,7). No se encontro otro recorrido de superficie evitando esa casilla, incluso ampliando la zona del mapa.
- Tras reconectar se verifico que los tres frutos persistian y que la primera casilla se libero, pero se bloqueo la siguiente (32097,32186,7). Corrida 8c44b04569b34698a59d1e16425d35ea. La ultima posicion observada del scout es (32098,32186,7), con 155 HP y 175 XP.
- El bucle queda detenido en ese punto: cosecha verificada, regreso pendiente. Antes de volver a intentar la ruta, comprobar en Astra y en el mapa que ocupa o bloquea el pasillo. No contar la retirada ni el encargo de Seymour como completados.
