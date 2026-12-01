# Conversión de video/audio a MP3 usando FFmpeg
import os
import subprocess

from app.utils import ruta_ffmpeg


def to_mp3(input_path: str, output_path: str, bitrate: str = "192k"):
    """Convierte cualquier video/audio a MP3. Lanza error si falla."""
    ffmpeg = ruta_ffmpeg()
    if not ffmpeg:
        raise FileNotFoundError(
            "No encontré ffmpeg. Poné ffmpeg.exe en la carpeta del proyecto o agregalo al PATH."
        )
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"No existe el archivo: {input_path}")

    comando = [
        ffmpeg, "-y", "-i", input_path,
        "-vn", "-acodec", "libmp3lame", "-b:a", bitrate,
        output_path,
    ]
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    resultado = subprocess.run(
        comando, capture_output=True, text=True, creationflags=flags
    )
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr[-300:] or "ffmpeg falló")
    return output_path
