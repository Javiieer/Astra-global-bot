# Build Recipe — TFS 1.8 Windows x64 Release (SHA 6ffdc34)

> Receta de build reproducible para TFS 1.8 Downgrade, protocolo 8.60, commit `6ffdc34aa1b5442a110288f229477e224e0d4230`.
>
> **Estado:** Solo receta. No se ha ejecutado el build. No se compila ni arranca nada en esta sesión.
> **Entrega esperada:** ZIP con `tfs.exe`, DLL necesarias y manifiesto con SHA del código, compilador y SHA-256 de archivos.
>
> **Advertencia:** El `tfs.exe` del Escritorio (`Desktop\SERVER 860 Global\forgottenserver-downgrade-1.8-8.60-main\tfs.exe`, SHA-256 `F032FAF570DE94036E0B0925B99FD0AC9488C15840D42B863FE10789B5DFC876`) es solo **candidato**; no hay trazabilidad de compilación que lo vincule al commit `6ffdc34`. No se reutiliza como verificado.

## 1. Verificación del checkout fuente (sin .git en tfs-lab)

La copia aislada en `runtime-local/tfs-lab/` **no tiene directorio `.git`**, por lo que **no se puede ejecutar `git rev-parse` dentro de ella**. El commit `6ffdc34aa1b5442a110288f229477e224e0d4230` se declara en:

- `runtime-local/LEEME.md`: "TFS: copia del commit local `6ffdc34aa1b5442a110288f229477e224e0d4230`"

Antes de construir, el titular debe verificar externamente que el contenido de `runtime-local/tfs-lab/` corresponda a ese commit (por ejemplo, comparando contra el remoto `Mateuzkl/forgottenserver-downgrade-1.8-8.60` o el SHA registrado en `LEEME.md`). Este documento no asume que la copia esté en ese commit; solo documenta que el build debe partir de él.

## 2. Prerrequisitos del runner (Windows)

| Herramienta | Versión mínima | Notas |
|---|---|---|
| Windows | 10 / 11 (x64) | Runner autorizado si la laptop no aguanta |
| Visual Studio | 17 2022 | Generador CMake, MSVC |
| MSVC | 19.44.35230 | Referencia `COMPATIBLE` (toolset 14.44.35207) |
| CMake | 3.20+ | `cmake_minimum_required(VERSION 3.20)` |
| Ninja | 1.11+ | Generador recomendado |
| vcpkg | commit `e456309491fd875487bf02b8a0dca76c1b1b00cc` | Baseline `9eec002df1cd109f8f104cd966a763daf9751489` |
| Triplet vcpkg | `x64-windows-static` | CRT estático, librerías vcpkg estáticas (x64) |

### Variables de entorno requeridas

```powershell
$env:VCPKG_ROOT = "C:\ruta\al\vcpkg"
$env:VCPKG_DEFAULT_TRIPLET = "x64-windows-static"
```

## 3. Pasos de build (basados en CMakeLists.txt de tfs-lab)

La copia aislada `runtime-local/tfs-lab/` **no tiene `CMakePresets.json`**. Los pasos se derivan de su `CMakeLists.txt` y de las opciones documentadas allí.

### Paso 1 — Bootstrap vcpkg (primera vez)

```powershell
cd C:\ruta\al\vcpkg
.\bootstrap-vcpkg.bat
```

### Paso 2 — Instalar dependencias de vcpkg

```powershell
vcpkg install --triplet x64-windows-static `
  abseil, asio, fmt, mio, openssl, pugixml, spdlog, simdutf, zlib `
  --feature lua --feature http --feature libmariadb
```

### Paso 3 — Configurar CMake (Release, x64, vcpkg)

```powershell
cd C:\Users\Slayer\Documents\BOT TIBIA TESTER\astra-global-bot\runtime-local\tfs-lab

cmake -S . -B build-release `
  -G "Visual Studio 17 2022" `
  -A x64 `
  -T host=x64 `
  -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_TOOLCHAIN_FILE=$env:VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake `
  -DVCPKG_TARGET_TRIPLET=x64-windows-static ^
  -DBUILD_TESTING=OFF ^
  -DBUILD_BENCHMARKING=OFF ^
  -DENABLE_ASAN=OFF ^
  -DENABLE_TSAN=OFF ^
  -DUSE_LUAJIT=OFF ^
  -DENABLE_NATIVE_OPTIMIZATIONS=ON ^
  -DENABLE_SLOW_TASK_DETECTION=OFF ^
  -DENABLE_PACKET_BACKLOG_DIAGNOSTICS=OFF ^
  -DSKIP_GIT=ON
```

### Paso 4 — Compilar (Release, limitado a 1–2 trabajos)

```powershell
cmake --build build-release --config Release -- /m:2
```

> `/m:2` limita el build local a 2 trabajos paralelos, adecuado para runners con recursos limitados. Usar `/m:1` en equipos muy restringidos.

### Paso 5 — Verificar artefactos de build

Después del build, confirmar existencia de:
- `build-release/tfs.exe`
- DLLs requeridas (vínculo estático de CRT y vcpkg, pero DLLs de runtime pueden ser necesarias)

## 4. Empaquetado (ZIP de entrega)

Crear ZIP con la siguiente estructura:

```
astra-tfs-6ffdc34-win-x64-release.zip
├── tfs.exe
├── manifest.json
├── libmariadb.dll          # si se enlaza dinámicamente
├── libcrypto-3-x64.dll     # si OpenSSL es dinámico
├── lua.dll                 # si Lua es dinámico
├── MSVCP140.dll            # CRT redistribuible (si no estático)
├── VCRUNTIME140.dll        # CRT redistribuible (si no estático)
├── VCRUNTIME140_1.dll      # CRT redistribuible (si no estático)
└── README.txt
```

### manifest.json (debe generarse durante el build)

```json
{
  "schemaVersion": 1,
  "component": "tfs",
  "artifactName": "tfs-6ffdc34-win-x64-release.zip",
  "source": {
    "repository": "Mateuzkl/forgottenserver-downgrade-1.8-8.60",
    "commit": "6ffdc34aa1b5442a110288f229477e224e0d4230",
    "shortCommit": "6ffdc34",
    "commitSource": "runtime-local/LEEME.md (declarado; no verificado via git en tfs-lab)"
  },
  "build": {
    "runner": "windows-autorizado",
    "runnerImage": "Windows 10/11 x64",
    "target": "windows-x64",
    "architecture": "x64",
    "configuration": "Release",
    "generator": "Visual Studio 17 2022",
    "compiler": "MSVC 19.44.35230",
    "compilerToolset": "14.44.35207",
    "cmake": "3.20+",
    "vcpkgBaseline": "9eec002df1cd109f8f104cd966a763daf9751489",
    "vcpkgToolCommit": "e456309491fd875487bf02b8a0dca76c1b1b00cc",
    "triplet": "x64-windows-static",
    "runtimeLibrary": "static CRT and static vcpkg libraries",
    "buildJobs": 2,
    "buildDate": "YYYY-MM-DDThh:mm:ssZ",
    "buildHost": "nombre-del-runner"
  },
  "files": [
    { "path": "tfs.exe", "sha256": "...", "sizeBytes": ... },
    { "path": "libmariadb.dll", "sha256": "...", "sizeBytes": ... },
    { "path": "libcrypto-3-x64.dll", "sha256": "...", "sizeBytes": ... },
    { "path": "lua.dll", "sha256": "...", "sizeBytes": ... },
    { "path": "MSVCP140.dll", "sha256": "...", "sizeBytes": ... },
    { "path": "VCRUNTIME140.dll", "sha256": "...", "sizeBytes": ... },
    { "path": "VCRUNTIME140_1.dll", "sha256": "...", "sizeBytes": ... },
    { "path": "z.dll", "sha256": "...", "sizeBytes": ... }
  ]
}
```

## 5. Opción: runner Windows autorizado (si la laptop no aguanta)

1. Preparar un runner Windows x64 con los prerrequisitos de la sección 2.
2. Copiar `runtime-local/tfs-lab/` al runner (código declarado en commit `6ffdc34`).
3. Ejecutar los pasos 2-5 en el runner con `/m:2` (o `/m:1` en equipos muy restringidos).
4. Transferir el ZIP resultante de vuelta al laboratorio aislado.
5. Verificar SHA-256 de `tfs.exe` y DLLs contra `manifest.json` antes de usar.

## 6. Advertencias

- **No reutilizar** el `tfs.exe` del Escritorio como verificado para el commit `6ffdc34`. Ese binario es solo candidato; no hay trazabilidad de compilación que lo vincule a esa revisión.
- **No ejecutar CI.** Este documento es solo una receta.
- **No arrancar servicios.** El build produce artefactos; no se inicia TFS.
- **No ejecutar `git rev-parse` en `runtime-local/tfs-lab/`** — no tiene `.git`. El commit se toma de `LEEME.md` y debe verificarse externamente.

## 7. Archivos relacionados

| Archivo | Descripción |
|---|---|
| `runtime-local/tfs-lab/CMakeLists.txt` | Configuración del build (C++23, vcpkg, unity build ON por defecto) |
| `runtime-local/tfs-lab/vcpkg.json` | Dependencias: abseil, asio, fmt, mio, openssl, pugixml, spdlog, simdutf, zlib; features: lua, http, libmariadb |
| `runtime-local/tfs-lab/vcpkg-configuration.json` | Overlay-ports: `vcpkg-overlays` |
| `runtime-local/LEEME.md` | Declara commit `6ffdc34aa1b5442a110288f229477e224e0d4230` para TFS |
