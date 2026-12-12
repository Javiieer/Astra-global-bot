# Encargos por nombre en Astra Lab

Pruebas locales del 12 de diciembre de 2026 sobre Mateuz 8.60. Un cliente a la vez, con parada si la memoria libre baja de 500 MiB. Los identificadores de ejecución corresponden a los archivos de reports del runner. Las cuentas, registros sin filtrar y archivos de ejecución se quedan en el laboratorio.

- Base de trabajo del bot `559d935` más los cambios de este lote.
- OTBM de laboratorio SHA-256 `E28ACA8065B44D8910C9FB20790D2EF5B54590C1AB2CD1985A576967A3DBFC4A`.
- Spawns SHA-256 `58835F3D747BEEECADEEDBD667257CBA5C7166F9E9547E69FA0A35CC8B735893`.
- Los recorridos se generan con el OTBM, los datos de objetos, las puertas y las recompensas locales. Un título del inventario histórico por sí solo no autoriza a ejecutar una ruta.

## Rookgaard

**Student Book Quest** pasó con provisiones en `2b4810b8149d4a9598fad71426045732`. Desde el templo en (32097,32220,7) llegó a (32097,32188,8), recibió el objeto 7879 de la caja en (32097,32187,8) y verificó el rechazo del segundo intento. Tras desconectar, la posición y el recuento guardados fueron `32097:32220:7:1`.

**Combat Knife Quest pasó en Astra** en `628a9f7c93a046c4aecf50cb7b54c52e`. Desde el templo llegó al cofre en (32102,32235,8), cobró el objeto 3292, recibió el rechazo del segundo intento y volvió. El estado guardado fue `32097:32220:7:1`. Al primer bloqueo en (32114,32216,8), el scout despejó la rata que ocupaba el paso, con límite de combate y vida. La pelea redujo su salud de 185 a 143.

**Student Book Quest pasó** en `2b4810b8149d4a9598fad71426045732`. Volvió al templo con el libro y el estado guardado fue `32097:32220:7:1`.

## Thais

En `0dd7f052919d40578838ac7c756e4ba3` el primer scout consumió la última poción de vida (2365 a 3065 HP), la última de maná (245 a 347 MP) y su último pescado. La comprobación de inventario insertó la compra antes del diálogo de la misión.

| Tienda | Objeto | Cantidad | Gasto en gp | Saldo en gp |
| --- | --- | ---: | ---: | ---: |
| Frodo | Carne 3577 | 3 | 15 | 50985 |
| Xodet | Ultimate Health Potion 7643 | 2 | 758 | 50227 |
| Xodet | Mana Potion 268 | 3 | 168 | 50059 |

**Black Bert pasó 3 de 3 casos**. El primer scout volvió a (32339,32206,6) tras gastar 941 gp. Con progreso 8 recibió el rechazo esperado y conservó los 50000 gp reservados. Con progreso 9, otros dos scouts compraron un Blood Crystal 8453 cada uno por 50000 gp. Uno pagó el importe exacto y el otro conservó una moneda de cristal. El informe cruzó los eventos de Astra con los tres registros guardados tras la desconexión.

El bot rodeó una rata en (32377,32208,7). Astra mostraba la puerta 1633 de (32396,32225,7) como transitable, pero el avance fue rechazado. Esperó hasta tener a Xodet al alcance, confirmó su saludo y la apertura del comercio desde (32396,32226,7). La puerta queda sin diagnóstico. En una ejecución anterior la segunda compra seguida falló. El bot ahora separa las órdenes 750 ms y comprueba cantidad y dinero antes de continuar.

## Límites observados

En `dc75871adffb4a7dba3c3e6fc0810194` el servidor rechazó otro ingreso de la misma cuenta tras desconectar al scout en combate. El lanzador ahora consulta la cuenta de laboratorio y espera hasta 105 segundos antes de crear otro personaje. No fuerza desconexiones. Una ruta desconocida, un rechazo del servidor o un tiempo agotado no demuestran un error del mapa.

## Puerta frente a Xodet

En el OTBM de QA, (32396,32225,7) contiene los objetos 409 y 1632. Mateuz identifica 1632 como puerta cerrada y 1633 como su versión abierta. `data/lib/core/doors.lua` registra la familia `1628/1629/1630` y `1631/1632/1633`. `data/scripts/actions/others/doors.lua` asigna la acción a ambas variantes. Usar 1632 la abre. Usar 1633 la cierra.

El fallo observado ocurrió cuando el cliente mostraba 1633 como transitable, pero la caminata fue rechazada. El explorador ahora obtiene las parejas cerrada/abierta directamente de `doors.lua`. Tras cinco intentos sin avance, detecta el sprite de puerta en la casilla y acciona el objeto. Si estaba abierta, la cierra y vuelve a abrirla. Registra cada transición y confirma el ID antes de reintentar el paso. La ruta debe volver a validarse junto a esa puerta en Astra. La última ejecución de comercio se detuvo antes de llegar al piso 7 porque el grafo de QA no encontró ruta desde el inicio en piso 6; no cuenta como prueba de la puerta.

Los encargos de tutorial y Blood Brothers usan sus guiones previos. No se revalidó la cadena completa en este lote. La reposición comercial solo se inserta en los controles de los dos cofres y de Black Bert. No se compran llaves ni se adivinan requisitos de otras misiones.
