# Respaldo y restauración — mapa y base de datos

**Regla de oro:** un respaldo no se da por probado hasta que se ha restaurado en un entorno aparte.

## Respaldo del mapa (OTBM)

1. El OTBM se lee por ruta local, en solo lectura; nunca se versiona en Git.
2. Registrar SHA-256 del archivo de origen en `docs/BASELINE.md` (§6).
3. Copiar el archivo a una carpeta de respaldo fuera del repositorio (ej. `backups/mapa/`).
4. Verificar el SHA-256 de la copia contra el origen.

## Respaldo de la base de datos (MariaDB del laboratorio)

1. Exportar solo la base de laboratorio (`astra_lab`), nunca datos de producción.
2. Guardar el dump fuera de Git (ej. `backups/db/`), con fecha y etiqueta de entorno.
3. No incluir credenciales en el nombre del archivo ni en el contenido.

## Restauración (validación obligatoria)

1. Desplegar un entorno de laboratorio aparte (distinto del de desarrollo).
2. Restaurar el OTBM por ruta y verificar su SHA-256 contra el registrado.
3. Restaurar el dump de la base en MariaDB local.
4. Arrancar TFS + Astra y ejecutar la prueba básica de juego.
5. Si la prueba pasa, el respaldo se considera válido; documentar fecha y resultado en `docs/BASELINE.md`.

## Nunca

- Restaurar respaldos directamente sobre producción.
- Guardar dumps o credenciales en el repositorio Git.
- Dar un respaldo por válido sin restaurarlo en un entorno aparte.
