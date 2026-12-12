"""One local Windows entry point for the isolated Global Bot Lab."""
from __future__ import annotations

import argparse
import ctypes
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser

REPO = Path(__file__).resolve().parents[1]
RUNTIME = (REPO / "../../runtime-local").resolve()
LOCAL = RUNTIME / "mariadb-lab"
DB_HOME = LOCAL / "extracted/mariadb-11.4.14-winx64"
TFS_HOME = LOCAL / "tfs-run"
LOOP = "127.0.0.1"
TFS_HASH = "7d4911334a86e293cd9eebddfb7a38d7888668ada48c51d24dc6b11d242568ec"
MAP_HASH = "e28aca8065b44d8910c9fb20790d2ef5b54590c1ab2cd1985a576967a3dbfc4a"
PANEL_URL = "http://127.0.0.1:5173/"
MIN_FREE_RAM_MIB = 500
PORTS = {"mariadb": 3307, "tfs": 7171, "tfs_game": 7172, "bot_api": 8091, "panel_react_ts": 5173}
PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
QUERY = r"""
$ErrorActionPreference='Stop'
$ports=3307,7171,7172,8091,5173,8093,8097
$listeners=@(Get-NetTCPConnection -State Listen | Where-Object {$_.LocalPort -in $ports})
$rows=@(foreach($s in $listeners){
  $p=Get-CimInstance Win32_Process -Filter ('ProcessId='+$s.OwningProcess)
  [pscustomobject]@{port=$s.LocalPort;bind=$s.LocalAddress;pid=$s.OwningProcess;exe=$p.ExecutablePath;args=$p.CommandLine}
})
$os=Get-CimInstance Win32_OperatingSystem
[pscustomobject]@{listeners=$rows; free=[math]::Floor($os.FreePhysicalMemory/1024)}|ConvertTo-Json -Compress -Depth 4
"""

def same_path(left, right):
    return bool(left) and os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))


def argv_windows(command):
    from ctypes import wintypes
    argc = ctypes.c_int()
    parse = ctypes.windll.shell32.CommandLineToArgvW
    parse.argtypes = (wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int))
    parse.restype = ctypes.POINTER(ctypes.c_wchar_p)
    free = ctypes.windll.kernel32.LocalFree
    free.argtypes = (ctypes.c_void_p,)
    free.restype = ctypes.c_void_p
    result = parse(command, ctypes.byref(argc))
    if not result:
        raise RuntimeError("No pude identificar el comando activo")
    try:
        return [result[i] for i in range(argc.value)]
    finally:
        free(result)


def components():
    python = Path(sys.executable).with_name("python.exe")
    node = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
    return (
        ("MariaDB", (3307,), DB_HOME / "bin/mariadbd.exe", DB_HOME, ("--defaults-file=" + str(DB_HOME / "my.ini"),)),
        ("TFS", (7171, 7172), TFS_HOME / "tfs.exe", TFS_HOME, ("--config=" + str(TFS_HOME / "config.lua"),)),
        ("Bot", (8091,), python, REPO, ("-B", "-m", "bot.server")),
        ("Panel", (5173,), Path(node), REPO / "panel", ("node_modules/vite/bin/vite.js", "--host", LOOP, "--strictPort")),
    )


def classify_ports(snapshot, spec):
    name, ports, exe, _, args = spec
    listeners = [row for row in snapshot["listeners"] if row["port"] in ports]
    if not listeners:
        return "APAGADO"
    if (len(listeners) != len(ports) or {row["port"] for row in listeners} != set(ports)
            or len({row["pid"] for row in listeners}) != 1):
        return "CONFLICTO"
    for row in listeners:
        if row["bind"] != LOOP or not same_path(row.get("exe"), exe) or row.get("argv", [])[1:] != list(args):
            return "CONFLICTO"
    return "ACTIVO"


def inspect():
    # CIM supplies local listener identities. No commands or passwords are displayed.
    result = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-Command", QUERY],
                            capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("No pude verificar puertos y memoria de Windows; no se inicia nada.")
    state = json.loads(result.stdout.decode("utf-8-sig"))
    for row in state["listeners"]:
        command = row.pop("args", None)
        row["argv"] = argv_windows(command) if command else []
    if type(state["free"]) is not int or state["free"] <= 0:
        raise RuntimeError("No pude medir la RAM libre.")
    return state


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_inputs(specs):
    with (REPO / "ports.json").open(encoding="utf-8-sig") as stream:
        services = json.load(stream)["services"]
    if any(services.get(key) != value for key, value in PORTS.items()):
        raise RuntimeError("Los puertos del repo no coinciden con el lab 8.60 fijado.")
    for name, _, exe, cwd, _ in specs:
        if not exe.is_file() or not cwd.is_dir():
            raise RuntimeError(f"Falta un componente local de {name}.")
    if not (REPO / "panel/node_modules/vite/bin/vite.js").is_file():
        raise RuntimeError("Faltan las dependencias locales del panel.")
    ini = (DB_HOME / "my.ini").read_text(encoding="utf-8-sig")
    db = {}
    for raw in ini.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")) or line == "[mysqld]":
            continue
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or key not in {"bind-address", "port", "datadir", "tmpdir", "log_error", "pid_file", "socket", "skip-networking"} or key in db:
            raise RuntimeError("Hay opciones no reconocidas en la configuración de MariaDB del lab.")
        db[key] = value.strip().strip('"')
    if db.get("bind-address") != LOOP or db.get("port") != "3307" or not same_path(db.get("datadir"), LOCAL / "data"):
        raise RuntimeError("La MariaDB no está configurada como instancia aislada.")
    for key, dest in {"tmpdir": "tmp", "log_error": "log/mariadb.err", "pid_file": "log/mariadb.pid",
                      "socket": "data/mysql.sock"}.items():
        if key in db and not same_path(db[key], LOCAL / dest):
            raise RuntimeError(f"MariaDB del lab apunta a otra ubicación: {key}.")
    if db.get("skip-networking", "0") != "0":
        raise RuntimeError("MariaDB no tiene red loopback habilitada.")
    if not (LOCAL / "data/mysql").is_dir():
        raise RuntimeError("Falta el directorio inicializado de MariaDB del lab.")
    config = (TFS_HOME / "config.lua").read_text(encoding="utf-8-sig")
    expected = {"ip": '"127.0.0.1"', "bindOnlyGlobalAddress": "true", "mysqlHost": '"127.0.0.1"',
                "mysqlPort": "3307", "mysqlDatabase": '"astra_lab"', "loginProtocolPort": "7171",
                "gameProtocolPort": "7172", "statusProtocolPort": "7171", "mapName": '"OTMap-ClientID"'}
    for key, value in expected.items():
        found = re.findall(r"(?m)^[ \t]*" + re.escape(key) + r"[ \t]*=[ \t]*([^\n\r]+)", config)
        if len(found) != 1 or found[0].split("--", 1)[0].strip() != value:
            raise RuntimeError(f"Configuración de lab no coincide: {key}.")
    if digest(TFS_HOME / "tfs.exe") != TFS_HASH or digest(TFS_HOME / "data/world/OTMap-ClientID.otbm") != MAP_HASH:
        raise RuntimeError("Cambió el binario de TFS o el mapa fijado; no se inicia la instancia.")


def status(state):
    items = [f"{spec[0]}: {classify_ports(state, spec)}" for spec in components()]
    optional = sorted({row["port"] for row in state["listeners"] if row["port"] in (8093, 8097) and row["bind"] == LOOP})
    return "\n".join([*items, f"RAM disponible: {state['free']:,} MiB",
                      "Visor opcional: " + ("puertos " + ", ".join(map(str, optional)) if optional else "sin servicios detectados")])


@contextmanager
def launch_lock():
    import msvcrt
    with (RUNTIME / ".workbench-start.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("Ya se está abriendo el lab desde otra ventana.") from None
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def ensure_stack(read=inspect, spawn=subprocess.Popen, emit=lambda _: None):
    with launch_lock():
        return _ensure_stack(read, spawn, emit)


def _ensure_stack(read, spawn, emit):
    specs = components()
    validate_inputs(specs)
    state = read()
    unavailable = [spec[0] for spec in specs if classify_ports(state, spec) == "CONFLICTO"]
    if unavailable:
        raise RuntimeError("Puerto ocupado o instancia no reconocida: " + ", ".join(unavailable))
    if any(classify_ports(state, spec) == "APAGADO" for spec in specs) and state["free"] < MIN_FREE_RAM_MIB:
        raise RuntimeError(f"RAM libre: {state['free']} MiB. Se necesitan {MIN_FREE_RAM_MIB} MiB para iniciar servicios faltantes.")
    logs = RUNTIME / "workbench-logs"
    for spec in specs:
        name, _, exe, cwd, args = spec
        state = read()
        current = classify_ports(state, spec)
        if current == "ACTIVO":
            emit(f"{name}: reutilizado")
            continue
        if current != "APAGADO":
            raise RuntimeError(f"{name}: no se inicia con el puerto en conflicto.")
        if state["free"] < MIN_FREE_RAM_MIB:
            raise RuntimeError(f"Memoria insuficiente para iniciar {name}; los servicios existentes siguen activos.")
        logs.mkdir(exist_ok=True)
        log = logs / f"{name.lower()}.log"
        with log.open("ab") as out:
            process = spawn([str(exe), *args], cwd=cwd, stdin=subprocess.DEVNULL,
                            stdout=out, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + (90 if name == "TFS" else 30)
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"{name} no inició. Revisa {log.name}.")
            observed = classify_ports(read(), spec)
            if observed == "ACTIVO":
                emit(f"{name}: iniciado")
                break
            if observed == "CONFLICTO" and name != "TFS":
                raise RuntimeError(f"{name}: otro proceso ocupa el puerto.")
            time.sleep(0.8)
        else:
            raise RuntimeError(f"{name} no confirmó sus puertos. Revisa {log.name}. No se fuerza un cierre.")
    return status(read())


def latest_report():
    parent = RUNTIME / "santiago-runner-860"
    files = list(parent.glob("*/reports/*.json"))
    if not files:
        return "Todavía no hay un informe de Santiago."
    report = max(files, key=lambda f: f.stat().st_mtime)
    content = json.loads(report.read_text(encoding="utf-8-sig"))
    blocked = (report.parents[1] / "ram-stop.json").exists()
    evidence = report.with_suffix(".log")
    confirmed = len(re.findall(r"OK (?:lab|detour) walk ", evidence.read_text(encoding="utf-8-sig"))) if evidence.exists() else 0
    return f"Último informe guardado: {'BLOCKED (RAM)' if blocked else content.get('Status', 'desconocido')}\nPasos confirmados: {confirmed}\nNo equivale a verificar el avance del diario.\nArchivo: {report.name}"


def check_quest(position, *, live=False, light=False):
    position = position.strip()
    if not re.fullmatch(r"\d{5},\d{5},[5-8]", position):
        raise RuntimeError("Escribe una posición QA confirmada, en formato x,y,z.")
    inventory = os.environ.get("ProgramFiles", r"C:\Program Files")
    candidates = [shutil.which("pwsh"), str(Path(inventory) / "PowerShell/7/pwsh.exe")]
    bundles = Path(inventory) / "WindowsApps"
    try:
        candidates.extend(map(str, bundles.glob("OpenAI.CodexPrimaryRuntime_*/dependencies/native/powershell/pwsh.exe")))
        candidates.extend(map(str, bundles.glob("OpenAI.CodexPrimaryRuntime.*/dependencies/native/powershell/pwsh.exe")))
    except OSError:
        pass
    shell = next((path for path in candidates if path and Path(path).is_file()), None)
    if not shell:
        raise RuntimeError("No encontré PowerShell 7. La ruta no se ejecutó.")
    argv = [shell, "-NoProfile", "-NonInteractive", "-File", str(REPO / "services/lab/santiago-runner.ps1"),
            "-FromPosition", position]
    if light:
        argv.append("-LightProfile")
    if live:
        argv.append("-RunPilot")
    result = subprocess.run(
        argv, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600 if live else 120,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    output = result.stdout.decode("utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(output[-2500:].strip() or "El verificador no pudo preparar la ruta.")
    if live:
        return "Terminó el piloto de interacción/navegación. No verifica por sí solo el diario.\n" + latest_report()
    idx = output.rfind('\n{')
    if idx < 0:
        raise RuntimeError("El verificador no devolvió un informe reconocible.")
    report = json.loads(output[idx:].strip())
    blockers = "; ".join(report["blockers"]) if report["blockers"] else "ninguno detectado"
    return (f"Ruta preparada: {report['steps']} pasos y {report['detours']} desvíos.\n"
            f"Sintaxis Lua: {report['syntax']} · RAM: {report['free_ram_mib']:.0f} MiB\n"
            f"Bloqueos para iniciar: {blockers}\n"
            "Prueba en juego: no se ejecutó.")


def gui(smoke=False):
    import tkinter as tk
    from tkinter import ttk, messagebox

    window = tk.Tk()
    window.title("Global Bot Lab · 8.60")
    window.geometry("690x465")
    window.minsize(650, 400)
    if smoke:
        window.withdraw()
    body = ttk.Frame(window, padding=22)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Global Bot Lab", font=("Segoe UI", 23, "bold")).pack(anchor="w")
    ttk.Label(body, text="Laboratorio 8.60 local · sin IA · no conecta al Global público").pack(anchor="w", pady=(0, 14))
    bar = ttk.Frame(body)
    bar.pack(fill="x")
    events = queue.Queue()
    buttons = []
    output = tk.Text(body, wrap="word", height=12, font=("Segoe UI", 11), padx=10, pady=10)
    def display(value):
        output.config(state="normal")
        output.delete("1.0", "end")
        output.insert("end", value)
        output.config(state="disabled")

    def run(label, action):
        for button in buttons:
            button.state(["disabled"])
        display(label)
        def task():
            try:
                events.put(("result", action()))
            except Exception as exc:
                events.put(("result", f"No se completó: {exc}"))
        threading.Thread(target=task, daemon=True).start()

    def open_lab():
        result = ensure_stack(emit=lambda line: events.put(("progress", line)))
        webbrowser.open(PANEL_URL)
        return result + "\nPanel abierto. La prueba de Santiago no se inicia automáticamente."

    for label, action, waiting in (
        ("Abrir laboratorio", open_lab, "Verificando el laboratorio; no se duplican servicios..."),
        ("Actualizar estado", lambda: status(inspect()), "Verificando puertos y RAM..."),
        ("Último informe", latest_report, "Leyendo evidencia guardada...")
    ):
        button = ttk.Button(bar, text=label, command=lambda t=waiting, a=action: run(t, a))
        button.pack(side="left", padx=(0, 7))
        buttons.append(button)
    quest = ttk.Frame(body)
    quest.pack(fill="x", pady=(12, 0))
    ttk.Label(quest, text="Posición QA (x,y,z)").pack(side="left")
    location = ttk.Entry(quest, width=20)
    location.pack(side="left", padx=(8, 8))
    light = tk.BooleanVar(value=True)
    def check_selected_position():
        value, use_light = location.get(), light.get()
        run("Preparando ruta local sin abrir Astra...", lambda: check_quest(value, light=use_light))
    check_button = ttk.Button(quest, text="Verificar ruta a Santiago", command=check_selected_position)
    check_button.pack(side="left")
    buttons.append(check_button)
    def run_selected_position():
        value, use_light = location.get().strip(), light.get()
        if not re.fullmatch(r"\d{5},\d{5},[5-8]", value):
            display("Escribe primero la posición QA confirmada (x,y,z).")
            return
        if messagebox.askyesno("Prueba de Global Bot Lab",
                              "¿Abrir solo el Astra de pruebas y ejecutar el piloto hacia Santiago?",
                              parent=window):
            run("Preparando el piloto QA y verificando memoria...", lambda: check_quest(value, live=True, light=use_light))
    live_button = ttk.Button(quest, text="Probar en juego", command=run_selected_position)
    live_button.pack(side="left", padx=(7, 0))
    buttons.append(live_button)
    ttk.Checkbutton(body, text="Perfil ligero de Astra QA (solo esta prueba)", variable=light).pack(anchor="w", pady=(6, 0))
    output.pack(fill="both", expand=True, pady=(14, 0))
    ttk.Label(body, text="Cerrar esta ventana no detiene el servidor ni la transmisión.").pack(anchor="w", pady=(8, 0))
    def poll():
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == "progress":
                    output.config(state="normal")
                    output.insert("end", "\n" + value)
                    output.config(state="disabled")
                else:
                    display(value)
                    for button in buttons:
                        button.state(["!disabled"])
        except queue.Empty:
            pass
        window.after(150, poll)
    if smoke:
        window.update_idletasks()
        display(status(inspect()))
        assert len(buttons) == 5 and "TFS:" in output.get("1.0", "end")
        window.destroy()
        return
    window.after(0, lambda: run("Verificando puertos y RAM...", lambda: status(inspect())))
    window.after(150, poll)
    window.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--smoke-ui", action="store_true")
    parser.add_argument("--reuse-check", action="store_true")
    parser.add_argument("--check-route", metavar="X,Y,Z")
    args = parser.parse_args()
    if args.check:
        validate_inputs(components())
        print(status(inspect()))
    elif args.check_route:
        print(check_quest(args.check_route))
    elif args.reuse_check:
        def never_spawn(*args, **kwargs):
            raise RuntimeError("Este chequeo no puede iniciar un proceso.")
        print(ensure_stack(spawn=never_spawn, emit=print))
    else:
        gui(args.smoke_ui)


if __name__ == "__main__":
    main()

