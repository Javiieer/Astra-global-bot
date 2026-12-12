# QA del cristal de sangre

Desde la raíz del bot con Astra Lab y su servidor local iniciados, ejecutar el comando del README. Omitir `-RunPilot` para calcular posiciones y validar sintaxis sin crear scouts. Solo funciona con las copias locales y las huellas fijadas por el runner.

La prueba usa una transacción para crear seis scouts nuevos en astra_lab. Conserva los anteriores para auditar resultados. Usa un cliente a 10 FPS y rota personajes. El anillo de invisibilidad evita parte del daño. La defensa solo selecciona Haunted Treelings adyacentes al cerrar el diálogo. El umbral de poción es 2650 HP. El lote se interrumpe por debajo de 100 HP, al detectar una sesión distinta o con Ctrl+Shift+F12. El monitor externo exige 500 MiB libres.

Cada carpeta de ejecución en `runtime-local/santiago-runner-860` contiene los eventos de Astra en `reports`, las muestras en `ram-samples.csv` y, si finaliza el recorrido, `saved.tsv` con filas de índice, etapa, cantidad de 8453 y cantidad de 8225 separadas por dos puntos. El veredicto de `crystal-summary.json` exige tanto los eventos ordenados como los seis estados persistidos. Un timeout queda sin verificar.

## Blood Brothers • Mission05 en Astra • 2026-12-12

Mateuz Global 8.60, revisión `bb6cac0`. Coinciden los SHA-256 de ambos NPC y de items.xml entre el laboratorio y el código local. La biblioteca crystalcompat coincide al normalizar finales de línea.

- Mapa ClientID `E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A`
- Spawns de QA `58835F3D747BEEECADEEDBD667257CBA5C7166F9E9547E69FA0A35CC8B735893`
- Corrida `7578c807ed9e4646bac7a4e5c718d49d` con seis casos aprobados, 660 MiB de memoria residente máxima del cliente y 1015 MiB libres como mínimo.

Cada scout comenzó junto al NPC en una casilla del OTBM. La posición de referencia fue 32910,31490,7 para A Wandering Soul y 32830,31277,7 para Julius. El bot buscó al NPC móvil en Astra y comprobó la mochila antes y después. Tras desconectarse, el laboratorio leyó el storage 704494253 y el inventario persistente.

| Scout | NPC | Etapa inicial | Entrada | Resultado confirmado | Etapa guardada |
|---|---|---:|---|---|---:|
| 1 | Soul | 1 | 8453 | Rechazó la carga y conservó 8453 | 1 |
| 2 | Soul | 2 | Sin cristal | Rechazó la carga sin crear objetos | 2 |
| 3 | Soul | 2 | 8453 | Transformó a 8225 y al repetir quedó un solo 8225 | 2 |
| 4 | Julius | 1 | 8453 | Reconoció el cristal y lo conservó | 2 |
| 5 | Julius | 2 | 8453 | Exigió la carga sin consumir el cristal | 2 |
| 6 | Julius | 2 | 8225 | Explicó el acceso y conservó 8225 | 3 |

Los intentos previos registraron daño de monstruos, parada por salud y rechazo por cuenta todavía conectada. Se equiparon knights de QA de nivel 200, grupo 1. El primer scout derrotó dos Haunted Treelings y esperó 69,15 s en el paso de salida segura. No se cambió la regla de una sesión por cuenta.

**Pendiente de probar** la obtención en Black Bert, el viaje entre NPC con el mismo personaje, dos cristales simultáneos, el decaimiento real de 24 horas y el acceso cooperativo de cuatro jugadores. Este lote acredita los diálogos indicados, no toda la quest.


## Repetición y límites

En `b6632b885f71471096c7a4c9ac4f52e7` Julius se despidió antes de la aceptación final. Cinco casos pasaron en el cliente y el lote quedó sin verificar. Se redujo la distancia de saludo a una casilla y se añadió un reintento limitado tras despedida explícita, volviendo a preguntar por la misión.

La corrida final `090619646a8c44baa9f208bb658c6ccd` aprobó los seis casos y los seis estados persistidos. Pico del cliente de 655 MiB, mínimo libre de 1067 MiB. No se activó el reintento en esta corrida. El perfil ligero ya no llama al analizador ausente al salir. Astra sigue avisando de preferencias locales sin escritura y una textura ausente. Se verificaron las diez huellas del perfil y el archivo de inicio de sesión después de cerrar.

## Black Bert en Astra

La corrida `bfe5705eaa1f45c49984f4db7247b387` aprobó tres casos y leyó los inventarios persistidos después de cada salida.

| Scout | Storage de Thieves Guild | Resultado | Estado guardado | Inventario final |
|---|---:|---|---:|---|
| 1 | 8 | Rechazó el comercio y conservó el dinero | 8 | 5 Crystal Coins, 0 Blood Crystal |
| 2 | 9 | Mostró Blood Crystal sin cargar a 50.000 gp y lo compró | 9 | 0 Crystal Coins, 1 Blood Crystal |
| 3 | 9 | Compró con cambio desde 6 Crystal Coins | 9 | 1 Crystal Coin, 1 Blood Crystal |

El cliente reportó un pico de 633 MiB y 1.100 MiB libres como mínimo. Se corrigió el catálogo para resolver explícitamente el ID de servidor `8453`, porque los estados cargado y sin cargar comparten el nombre visible `blood crystal`. La tienda sigue protegida por `TheThievesGuildQuest.Questline >= 9`.
