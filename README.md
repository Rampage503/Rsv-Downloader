<img width="1322" height="663" alt="image" src="https://github.com/user-attachments/assets/c1e709c1-24b4-420d-af5a-54a8e6a3d159" />


# RSV Downloader

Aplicación de escritorio para Windows que permite descargar videos y audio desde enlaces compatibles con [yt-dlp](https://github.com/yt-dlp/yt-dlp). También incluye una herramienta para convertir archivos locales de video o audio a MP3.

La aplicación está hecha en Python y ofrece una interfaz sencilla para analizar enlaces, elegir formato y calidad, y encontrar los archivos descargados.

## Funciones

- Descarga de video en MP4 con opciones de hasta 480p, 720p, 1080p y 4K, según las opciones disponibles en el sitio.
- Descarga de audio en MP3 a 128, 192, 256 o 320 kbps.
- Vista previa del título, autor, duración y miniatura antes de descargar.
- Progreso de descarga y acceso a la carpeta y al archivo resultante.
- Conversión de archivos locales de video y audio a MP3.
- Uso opcional de cookies del navegador para contenido que requiere iniciar sesión.

La disponibilidad depende del sitio de origen y puede cambiar con el tiempo.

## Requisitos

- Windows
- Python instalado y disponible desde PowerShell con el comando `py`
- Conexión a internet para instalar dependencias y descargar contenido

## Instalación

Abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
py -m pip install -r requirements.txt
```

## Iniciar la aplicación

Desde la carpeta del proyecto, ejecuta:

```powershell
py main.py
```

## Descargas y ajustes

Por defecto, los archivos se guardan en la carpeta **Descargas** de Windows. Puedes cambiar la carpeta de destino en `settings.json`, en la propiedad `download_folder`.

La aplicación usa `imageio-ffmpeg` para las tareas que requieren FFmpeg. También puedes usar una instalación propia de FFmpeg disponible en `PATH` o colocar `ffmpeg.exe` en la carpeta del proyecto. El ejecutable `ffmpeg.exe` no se incluye en este repositorio.

## Actualizar yt-dlp

Si un sitio deja de funcionar, actualiza yt-dlp con:

```powershell
py -m pip install --upgrade yt-dlp
```

## Uso responsable

Descarga o convierte únicamente contenido para el que tengas autorización. Respeta los derechos de autor y las condiciones de uso de cada plataforma.
