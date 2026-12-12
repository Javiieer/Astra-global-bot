# MariaDB Isolada — Pasos para el laboratorio 8.60

> Configuración exclusiva del laboratorio aislado (loopback, puerto 3307 de ports.json).
> No se copian configs, claves ni datos del servidor original.

## 1. Prerrequisitos

| Elemento | Valor |
|---|---|
| Servidor | MariaDB 10.x o 11.x (Windows x64) |
| Puerto | 3307 (de ports.json) |
| Host | 127.0.0.1 (loopback únicamente) |
| Base de datos | `astra_lab` |
| Usuario | `lab_user` |
| Contraseña | Local, generada en este entorno (no de producción) |

## 2. Instalación de MariaDB

```powershell
# Descargar e instalar MariaDB MSI para Windows x64
# Durante la instalación:
# - Puerto: 3307
# - Red: 127.0.0.1 solamente (no exponer en red externa)
# - Contraseña de root: generar localmente, no usar de producción
```

## 3. Crear base de datos y usuario de laboratorio

```sql
-- Ejecutar como root de MariaDB local
CREATE DATABASE IF NOT EXISTS astra_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'lab_user'@'127.0.0.1' IDENTIFIED BY 'CAMBIAR_EN_ENTORNO_LOCAL';

GRANT ALL PRIVILEGES ON astra_lab.* TO 'lab_user'@'127.0.0.1';

FLUSH PRIVILEGES;
```

## 4. Importar esquema de TFS (schema.sql)

El esquema de la base de datos está en `runtime-local/tfs-lab/schema.sql`:

```powershell
cd C:\Users\Slayer\Documents\BOT TIBIA TESTER\astra-global-bot\runtime-local\tfs-lab

# Importar esquema (ejemplo con mariadb client)
mariadb -u lab_user -pCAMBIAR_EN_ENTORNO_LOCAL -h 127.0.0.1 -P 3307 astra_lab < schema.sql
```

> **Nota:** Revisar `schema.sql` antes de importar. No usar dumps de producción.

## 5. Verificación de conectividad

```powershell
# Probar conexión desde PowerShell
mariadb -u lab_user -pCAMBIAR_EN_ENTORNO_LOCAL -h 127.0.0.1 -P 3307 -e "SELECT 1;"
```

Resultado esperado: `1` sin errores.

## 6. Seguridad del laboratorio

| Regla | Descripción |
|---|---|
| Loopback únicamente | MariaDB escucha en 127.0.0.1:3307, no en interfaces externas |
| Sin credenciales de producción | `lab_user` y contraseña son locales del laboratorio |
| Sin dumps de producción | No importar datos de servidores reales |
| base de datos aislada | `astra_lab` solo para pruebas de laboratorio |

## 7. Archivos relacionados

| Archivo | Descripción |
|---|---|
| `services/lab/config.lua.template` | Plantilla de config.lua para TFS (puerto 7171, MariaDB 3307) |
| `ports.json` | Puerto MariaDB: 3307, TFS: 7171 |
| `runtime-local/tfs-lab/schema.sql` | Esquema de base de datos de TFS |
