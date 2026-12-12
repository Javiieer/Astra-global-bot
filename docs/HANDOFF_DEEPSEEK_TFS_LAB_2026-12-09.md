# Handoff para DeepSeek: autenticación del laboratorio Astra 8.60

Fecha: 2026-12-09. Alcance: Astra-global-bot, copia local de laboratorio. No usar recursos del Global original.

## Qué quedó reparado y cómo se verificó

- **MariaDB portable: PASS.** Arrancó en PowerShell usando `runtime-local/mariadb-lab/extracted/mariadb-11.4.14-winx64/my.ini` junto al paquete extraído, no el `data/my.ini` anidado en ese paquete. Usó el datadir existente `runtime-local/mariadb-lab/data` y quedó escuchando solo en `127.0.0.1:3307`; el mismo PID (9212 durante la prueba) seguía activo después de 43 segundos y durante el intento de TFS. El arranque normal no reprodujo Errcode 22; no se demostró la causa exacta de aquel error en el harness.
- **Autenticación: PASS.** El valor anterior de `mysqlPass` de TFS dio ERROR 1045. La credencial guardada del lab era distinta y respondió `SELECT 1` por TCP a `astra_lab` como `lab_user`. Se sincronizó únicamente `mysqlPass` en `runtime-local/mariadb-lab/tfs-run/config.lua`. El comprobador Lua aprobó el archivo corregido; la consulta volvió a pasar usando el valor del config guardado. No se cambió la contraseña de la cuenta ni se reinicializó, reimportó o migró la base.
- **Preflight de TFS: PASS.** TFS 1.8 / 8.60, revisión 6ffdc34, ZIP y binario verificados. Paquete de AstraClient 97f14c7 verificado por su manifiesto interno; A3279F57… es el SHA-256 del EXE, no del ZIP. OTBM y sus XML coinciden por SHA-256; spawn QA (32097, 32219, 7). Había 1925 MiB disponibles antes del arranque. La configuración del lab liga TFS a loopback en 7171/7172.

## Qué sigue bloqueado

- **Arranque de TFS: FAIL.** Un intento desde `tfs-run` con su `tfs.exe` mostró el banner y luego `[CRITICAL] Signal received: SIGABRT, >> shutting down`; el proceso salió con código 3. No quedaron puertos 7171/7172 en escucha. No se vio ERROR 1045 en ese intento. La consulta de preflight sí autenticó; eso no prueba que el propio TFS alcanzara la etapa de conexión.
- **LIVE: NOT RUN.** Astra no se abrió y no se movió ningún personaje. No hubo stage, commit, push ni publicación. No se leyó ni modificó el Global original.

## Por dónde retomar

Diagnostica el SIGABRT, no vuelvas a reparar MariaDB ni a editar las credenciales. Antes de cualquier intento adicional, averigua qué etapa alcanzó el proceso después del banner: revisa el arranque en `src/otserv.cpp` a partir de `printServerVersion()`, los logs del lab y si hay un evento de aplicación de Windows para ese intento. Usa solo el runtime aislado, no imprimas contraseñas ni contenido de claves. No relances en bucle ni declares LIVE hasta la prueba manual de Javier.

## Actualización: TFS local en línea

El SIGABRT se localizó después de abrir MariaDB y en la carga de ítems. Faltaba data/items/items.otb. Se completó el datapack de tfs-run desde tfs-lab, agregando 3056 archivos sin sobrescribir los existentes ni modificar el OTBM, sus XML o config.lua. TFS 1.8 confirmó SERVER ONLINE para protocolo 860 y un mismo proceso escuchó en 127.0.0.1:7171 y :7172. MariaDB quedó en :3307 y el backend Python en :8091. No se inició el bot.

Pendiente: falta el par de assets 8.60 Tibia.dat y Tibia.spr en astra-run/data/things/860; 860.rar allí es un puntero Git LFS de 133 bytes y el ZIP de Astra no trae los assets. Se extrajo y verificó AstraClient.exe, sin lanzarlo ni instalar el módulo de Sentinel. Con ~1121 MiB de RAM disponible se evitó iniciar Vite/Astra para conservar el piso de 1024 MiB. TFS reportó errores Lua, entre ellos Storage nil en edron_elemental_spheres.lua; no bloqueó el arranque, pero no hay QA de quests. Inicio de sesión y telemetría real: NOT RUN.
