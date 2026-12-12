"""NVIDIA inference and user-bound Windows DPAPI storage for the local lab."""
import ctypes as ct
import http.client
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time

MODEL = "nvidia/nemotron-3-super-120b-a12b"
_lock = threading.Lock()
_last_check = None
_last_error = None


class Blob(ct.Structure):
    _fields_ = [("size", ct.c_uint32), ("data", ct.c_void_p)]


def _crypt(data, *, decrypt=False):
    buffer = ct.create_string_buffer(data)
    source = Blob(len(data), ct.addressof(buffer))
    out = Blob()
    dll = ct.windll.crypt32
    fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    # CRYPTPROTECT_UI_FORBIDDEN. Do not use machine-wide protection.
    if not fn(ct.byref(source), None, None, None, None, 1, ct.byref(out)):
        raise OSError("DPAPI unavailable")
    try:
        return ct.string_at(out.data, out.size)
    finally:
        ct.memset(out.data, 0, out.size)
        ct.windll.kernel32.LocalFree(ct.c_void_p(out.data))


def _path():
    if os.name != "nt" or not os.environ.get("LOCALAPPDATA"):
        raise OSError("Windows profile required")
    path = (Path(os.environ["LOCALAPPDATA"]) / "AstraGlobalBot" / "nvidia.dpapi").resolve()
    if path.is_relative_to(Path(__file__).resolve().parents[1]):
        raise OSError("Storage inside repository")
    return path


def _save(key):
    path = _path()
    encrypted = _crypt(key.encode("ascii"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(encrypted)
            f.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


class ProviderError(Exception):
    pass


def _completion(key, prompt, limit):
    conn = http.client.HTTPSConnection("integrate.api.nvidia.com", timeout=30)
    payload = json.dumps({"model": MODEL, "stream": False, "max_tokens": limit,
                          "messages": [{"role": "user", "content": prompt}]})
    try:
        conn.request("POST", "/v1/chat/completions", payload,
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        reply = conn.getresponse()
        if reply.status != 200:
            raise ProviderError({401: "invalid", 403: "access", 404: "model",
                                 429: "quota"}.get(reply.status, "provider"))
        result = json.loads(reply.read(128 * 1024))
        choice = result["choices"][0]
        answer = choice["message"].get("content")
        if not isinstance(answer, str) or not answer.strip():
            raise ProviderError("empty")
        return answer.strip()
    except (OSError, http.client.HTTPException):
        raise ProviderError("network") from None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise ProviderError("provider") from None
    finally:
        conn.close()


def complete(prompt, max_tokens=1024):
    """For the local planner. Never return a credential to the panel."""
    return _completion(_crypt(_path().read_bytes(), decrypt=True).decode("ascii"), prompt, max_tokens)


def status():
    try:
        saved = _path().is_file()
    except OSError:
        return {"saved": False, "error": "storage", "model": MODEL}
    return {"saved": saved, "model": MODEL, "checked": _last_check if saved else None,
            "error": _last_error if saved else None}


def configure(body):
    global _last_check, _last_error
    if not isinstance(body, dict) or not _lock.acquire(False):
        return 409, {"error": "busy"}
    try:
        if body.get("action") == "prompt":
            if not _last_check or _last_error or not _path().is_file():
                return 409, {"error": "verify_first"}
            prompt = body.get("prompt")
            if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 1500:
                return 400, {"error": "prompt"}
            if "nvapi-" in prompt.lower():
                return 400, {"error": "secret"}
            from bot.quest_by_name import MODES
            context = "\n".join(f"- {name}: {scope}" for name, (_, scope) in MODES.items())
            answer = complete(
                "Eres el asistente de QA de Astra Global Bot, Mateuz TFS 1.8, Tibia 8.60. "
                "Responde en español. Solo propones planes. No tienes acceso al juego ni a registros. "
                "Distingue lo pendiente de lo observado y nunca inventes coordenadas o resultados. "
                "Indica requisitos, pasos, evidencias y regreso. Encargos disponibles con su alcance:\n"
                + context + "\nSolicitud del usuario:\n" + prompt.strip(), 2048)
            return 200, {**status(), "answer": answer}
        if body == {"action": "remove"}:
            _path().unlink(missing_ok=True)
            _last_check = _last_error = None
            return 200, status()
        probe = "Reply with just the word OK."
        if body == {"action": "verify"}:
            if not _path().is_file():
                return 400, {"error": "missing"}
            complete(probe, 512)
        elif body.get("action") == "activate" and isinstance(body.get("key"), str):
            key = body["key"].strip()
            if not re.fullmatch(r"[!-~]{12,2048}", key):
                return 400, {"error": "format"}
            _completion(key, probe, 512)
            _save(key)
        else:
            return 400, {"error": "format"}
        _last_check, _last_error = int(time.time()), None
        return 200, status()
    except ProviderError as exc:
        if body.get("action") == "verify" or (body.get("action") == "prompt" and str(exc) in {"invalid", "access"}):
            _last_error = str(exc)
        return 502, {"error": str(exc)}
    except (OSError, UnicodeError):
        return 503, {"error": "storage"}
    finally:
        _lock.release()
