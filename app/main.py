import os
import threading
from urllib.request import Request, urlopen

import yt_dlp

from app.utils import clean_url, formato_duracion, mensaje_error

CALIDADES_VIDEO = ["480p", "720p", "1080p", "4K"]
CALIDADES_MP3 = ["128", "192", "256", "320"]
NAVEGADORES = ["Ninguno", "Chrome", "Edge", "Firefox", "Brave", "Opera", "Vivaldi"]


def _cookies(browser):
    return {"cookiesfrombrowser": (browser.lower(),)} if browser and browser != "Ninguno" else {}


def obtener_preview(url, navegador="Ninguno"):
    url = clean_url(url)
    if not url.startswith(("http://", "https://")):
        raise ValueError("Pega un enlace válido que empiece con http:// o https://")
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, **_cookies(navegador)}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    miniatura = None
    if info.get("thumbnail"):
        try:
            req = Request(info["thumbnail"], headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=10) as response:
                miniatura = response.read(4_000_000)
        except Exception:
            pass
    return {"titulo": info.get("title") or "Video", "autor": info.get("uploader") or info.get("channel") or "", "duracion": formato_duracion(info.get("duration")), "miniatura": miniatura, "aviso": ""}


def descargar(url, tipo, calidad_video, calidad_mp3, callback, navegador, carpeta):
    def trabajo():
        try:
            os.makedirs(carpeta, exist_ok=True)
            es_mp3 = str(tipo).lower() in ("mp3", "audio")
            if es_mp3:
                fmt = "bestaudio/best"
                postprocessors = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": str(calidad_mp3)}]
            else:
                limite = {"480p": 480, "720p": 720, "1080p": 1080, "4K": 2160}.get(calidad_video, 1080)
                fmt = f"bestvideo[height<={limite}]+bestaudio/best[height<={limite}]/best"
                postprocessors = []

            def progreso(info):
                if info.get("status") == "downloading":
                    total = info.get("total_bytes") or info.get("total_bytes_estimate") or 0
                    if total:
                        callback("progress", min(1.0, info.get("downloaded_bytes", 0) / total))
                    callback("status", f"Descargando... {info.get('_percent_str', '').strip()} {info.get('_speed_str', '')}".strip())
                elif info.get("status") == "finished":
                    callback("status", "Procesando archivo con FFmpeg...")

            opts = {"format": fmt, "outtmpl": os.path.join(carpeta, "%(title).180B [%(id)s].%(ext)s"), "noplaylist": True, "quiet": True, "no_warnings": True, "progress_hooks": [progreso], "windowsfilenames": True, "merge_output_format": "mp4", "postprocessors": postprocessors, **_cookies(navegador)}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(clean_url(url), download=True)
                archivo = ydl.prepare_filename(info)
            if es_mp3:
                archivo = os.path.splitext(archivo)[0] + ".mp3"
            elif not os.path.isfile(archivo) and os.path.isfile(os.path.splitext(archivo)[0] + ".mp4"):
                archivo = os.path.splitext(archivo)[0] + ".mp4"
            callback("done", {"titulo": info.get("title") or os.path.basename(archivo), "archivo": archivo if os.path.isfile(archivo) else None, "carpeta": carpeta})
        except Exception as exc:
            callback("error", mensaje_error(exc))
        finally:
            callback("end", None)

    threading.Thread(target=trabajo, daemon=True).start()
