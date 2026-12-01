# Funciones chiquitas: rutas, configuración, ffmpeg, limpieza de links
import json
import os
import re
import shutil
import subprocess
import sys

# Carpeta raíz del proyecto (también funciona si lo convertís a .exe con PyInstaller)
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Recursos empaquetados (assets). Con PyInstaller --onefile se extraen a una carpeta temporal (_MEIPASS)
RESOURCE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)

SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")
STYLE_PATH = os.path.join(BASE_DIR, "style.json")

DEFAULT_SETTINGS = {
    "quality": "1080p",
    "mp3_quality": "192",
    "cookies_browser": "Ninguno",
    "download_folder": "",      # vacío = carpeta Descargas de Windows
    "theme": "dark-red",
}

DEFAULT_STYLE = {
    "bg": "#0b0b10",
    "panel": "#12121a",
    "card": "#1a1a24",
    "field": "#0f0f16",
    "accent": "#FF2D2D",
    "accent_hover": "#d61f1f",
    "text": "#ffffff",
    "muted": "#9a9aaf",
    "ok": "#00E676",
    "btn": "#2a2a3a",
    "btn_hover": "#37374a",
}

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _leer_json(path: str, defaults: dict) -> dict:
    """Lee un JSON; si no existe o está roto, devuelve los valores por defecto."""
    data = dict(defaults)
    try:
        with open(path, encoding="utf-8") as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass
    return data


def load_settings(path: str = SETTINGS_PATH) -> dict:
    return _leer_json(path, DEFAULT_SETTINGS)


def save_settings(data: dict, path: str = SETTINGS_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_style(path: str = STYLE_PATH) -> dict:
    return _leer_json(path, DEFAULT_STYLE)


def resolve_folder(ruta: str) -> str:
    """Convierte una ruta relativa de settings.json en absoluta (desde la raíz del proyecto)."""
    if os.path.isabs(ruta):
        return ruta
    return os.path.join(BASE_DIR, ruta)


# ---------- carpeta de descargas ----------
def carpeta_descargas() -> str:
    """Carpeta 'Descargas' real del usuario (aunque la haya movido de disco)."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [
                    ("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                    ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8),
                ]

            # FOLDERID_Downloads
            guid = GUID(
                0x374DE290, 0x123F, 0x4565,
                (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B),
            )
            ruta = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(
                ctypes.byref(guid), 0, None, ctypes.byref(ruta)
            ) == 0:
                valor = ruta.value
                ctypes.windll.ole32.CoTaskMemFree(ruta)
                if valor:
                    return valor
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


def carpeta_destino(ajustes: dict) -> str:
    """Donde se guardan las descargas: la elegida en settings o, si está vacía, Descargas."""
    ruta = (ajustes.get("download_folder") or "").strip()
    return resolve_folder(ruta) if ruta else carpeta_descargas()


def abrir_carpeta(ruta: str):
    os.makedirs(ruta, exist_ok=True)
    if os.name == "nt":
        os.startfile(ruta)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", ruta])
    else:
        subprocess.Popen(["xdg-open", ruta])


def mostrar_archivo(ruta: str):
    """Abre el Explorador con el archivo seleccionado (o la carpeta si no existe)."""
    if os.name == "nt" and os.path.isfile(ruta):
        subprocess.Popen(["explorer", f"/select,{os.path.normpath(ruta)}"])
    else:
        abrir_carpeta(ruta if os.path.isdir(ruta) else os.path.dirname(ruta))


# ---------- links y mensajes ----------
def clean_url(url: str) -> str:
    """Limpia espacios y quita el parámetro de playlist."""
    return url.strip().split("&list=")[0]


def is_valid_url(url: str) -> bool:
    return url.lower().startswith(("http://", "https://"))


def quitar_ansi(texto: str) -> str:
    """yt-dlp mete códigos de color en los errores; los quitamos."""
    return _ANSI.sub("", texto)


def mensaje_error(e: Exception) -> str:
    """Convierte errores técnicos de yt-dlp en mensajes que se entiendan."""
    t = quitar_ansi(str(e)).strip()
    b = t.lower()
    if "cookie" in b and ("copy" in b or "database" in b or "decrypt" in b or "could not" in b):
        return "🍪 No pude leer las cookies. Cierra el navegador elegido por completo o prueba con Firefox."
    if "logged-in" in b or "log in" in b or "login" in b or "--cookies" in b or "sign in" in b:
        return ("🔒 Este video pide iniciar sesión. Elige tu navegador en «Cookies» "
                "(con tu sesión abierta ahí) y prueba de nuevo.")
    if "private video" in b:
        return "🔒 Es un video privado."
    if "unsupported url" in b:
        return "❌ Esa página no está soportada o el link no apunta a un video."
    if "getaddrinfo" in b or "urlopen error" in b or "unable to download webpage" in b:
        return "🌐 No pude conectar. Revisa tu internet."
    if "ffmpeg" in b and ("not found" in b or "not installed" in b):
        return "❌ Falta ffmpeg. Instala las dependencias: pip install -r requirements.txt"
    return "❌ " + t.replace("ERROR: ", "")[:180]


def formato_duracion(seg) -> str:
    try:
        seg = int(seg)
    except (TypeError, ValueError):
        return ""
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def recurso(*partes) -> str:
    """Ruta a un archivo de assets, tanto en modo script como dentro del .exe."""
    return os.path.join(RESOURCE_DIR, *partes)


def ruta_ffmpeg():
    """ffmpeg local -> ffmpeg del PATH -> ffmpeg que trae imageio-ffmpeg. None si no hay ninguno."""
    for carpeta in (BASE_DIR, RESOURCE_DIR):
        for nombre in ("ffmpeg.exe", "ffmpeg"):
            local = os.path.join(carpeta, nombre)
            if os.path.isfile(local):
                return local
    en_path = shutil.which("ffmpeg")
    if en_path:
        return en_path
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass
    return None

