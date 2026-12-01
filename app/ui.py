import io
import os
import queue
import threading
import webbrowser
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageOps

from app.converter import to_mp3
from app.downloader import (
    CALIDADES_MP3, CALIDADES_VIDEO, NAVEGADORES, descargar, obtener_preview,
)
from app.utils import (
    abrir_carpeta, carpeta_destino, load_settings, load_style, mostrar_archivo,
    recurso, save_settings,
)

ctk.set_appearance_mode("dark")
# No usamos set_default_color_theme: los colores se ponen manual desde style.json

LINK_DONACION = "https://paypal.me/rampagesv"
VERSION = "2.0"
FUENTE = "Segoe UI"
THUMB = (160, 90)


class RSVApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.c = load_style()
        self.ajustes = load_settings()
        self.historial = []
        self.ultimo = None          # última descarga completada
        self.ultimo_conv = None     # último MP3 convertido
        self.archivo_conv = None
        self.ocupado = False
        self._thumb_ref = None

        self.title("RSV Downloader")
        self.geometry("1000x720")
        self.minsize(960, 700)
        self.configure(fg_color=self.c["bg"])
        self.after(300, self._poner_icono)  # CTk pone su icono a los 200ms; el nuestro va después

        # Cola para pasar mensajes de los hilos a la ventana (tkinter no es thread-safe)
        self.cola = queue.Queue()
        self.after(100, self._procesar_cola)

        self.logo_img = self._cargar_logo(64)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._crear_sidebar()

        self.contenedor = ctk.CTkFrame(self, fg_color="transparent")
        self.contenedor.grid(row=0, column=1, sticky="nsew", padx=24, pady=18)
        self.contenedor.grid_columnconfigure(0, weight=1)
        self.contenedor.grid_rowconfigure(0, weight=1)

        self.paginas = {}
        self._crear_pag_descargador()
        self._crear_pag_descargas()
        self._crear_pag_convertidor()
        self._crear_pag_acerca()
        self._mostrar("descargar")

    # ---------- helpers de estilo ----------
    def _card(self, parent, **kw):
        return ctk.CTkFrame(parent, corner_radius=14, fg_color=self.c["card"], **kw)

    def _titulo(self, parent, titulo, sub):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        ctk.CTkLabel(f, text=titulo, font=(FUENTE, 26, "bold"), text_color=self.c["text"]).pack(anchor="w")
        ctk.CTkLabel(f, text=sub, font=(FUENTE, 13), text_color=self.c["muted"]).pack(anchor="w")
        return f

    def _boton_sec(self, parent, texto, comando, **kw):
        kw.setdefault("height", 40)
        return ctk.CTkButton(
            parent, text=texto, command=comando, corner_radius=10,
            fg_color=self.c["btn"], hover_color=self.c["btn_hover"],
            text_color=self.c["text"], font=(FUENTE, 13, "bold"), **kw,
        )

    def _boton_rojo(self, parent, texto, comando, **kw):
        return ctk.CTkButton(
            parent, text=texto, command=comando, corner_radius=12,
            fg_color=self.c["accent"], hover_color=self.c["accent_hover"],
            text_color="white", font=(FUENTE, 15, "bold"), **kw,
        )

    def _menu(self, parent, valores, ancho=150):
        return ctk.CTkOptionMenu(
            parent, values=valores, width=ancho, height=36, corner_radius=10,
            fg_color=self.c["btn"], button_color=self.c["accent"],
            button_hover_color=self.c["accent_hover"], dropdown_fg_color=self.c["card"],
            dropdown_hover_color=self.c["btn_hover"], font=(FUENTE, 13),
        )

    def _etiqueta(self, parent, texto):
        return ctk.CTkLabel(parent, text=texto, font=(FUENTE, 12), text_color=self.c["muted"], anchor="w")

    # ---------- icono / logo ----------
    def _poner_icono(self):
        """Icono de la barra de título y de la barra de tareas."""
        for nombre in ("logo.ico", "icon.ico"):
            ruta = recurso("assets", nombre)
            try:
                if os.path.getsize(ruta) > 0:
                    self.iconbitmap(ruta)
                    return
            except Exception:
                continue

    def _cargar_logo(self, tam):
        for nombre in ("logo.png", "logo.ico", "icon.ico"):
            ruta = recurso("assets", nombre)
            try:
                if os.path.getsize(ruta) > 0:
                    img = Image.open(ruta).convert("RGBA")
                    return ctk.CTkImage(light_image=img, dark_image=img, size=(tam, tam))
            except Exception:
                continue
        return None

    # ---------- barra lateral ----------
    def _crear_sidebar(self):
        sb = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color=self.c["panel"])
        sb.grid(row=0, column=0, sticky="nsew")
        sb.grid_propagate(False)
        sb.grid_columnconfigure(0, weight=1)
        sb.grid_rowconfigure(20, weight=1)

        if self.logo_img:
            ctk.CTkLabel(sb, image=self.logo_img, text="").grid(row=0, column=0, pady=(26, 6))
        ctk.CTkLabel(sb, text="RSV DOWNLOADER", font=(FUENTE, 17, "bold"),
                     text_color=self.c["accent"]).grid(row=1, column=0)
        ctk.CTkLabel(sb, text=f"by RampageSv  ·  v{VERSION}", font=(FUENTE, 11),
                     text_color=self.c["muted"]).grid(row=2, column=0, pady=(0, 26))

        self.nav = {}
        items = [
            ("descargar", "⬇   Descargador"),
            ("descargas", "📁   Descargas"),
            ("convertir", "🔄   Convertidor"),
            ("acerca", "ℹ   Acerca de"),
        ]
        for i, (clave, texto) in enumerate(items):
            b = ctk.CTkButton(
                sb, text=texto, anchor="w", height=44, corner_radius=10, font=(FUENTE, 14),
                fg_color="transparent", hover_color=self.c["card"], text_color=self.c["text"],
                command=lambda k=clave: self._mostrar(k),
            )
            b.grid(row=3 + i, column=0, sticky="ew", padx=14, pady=3)
            self.nav[clave] = b

        # DONAR (abajo)
        donar = ctk.CTkFrame(sb, fg_color="transparent")
        donar.grid(row=21, column=0, pady=(0, 16))
        ctk.CTkLabel(donar, text="Donar", font=(FUENTE, 12, "bold"), text_color=self.c["ok"]).pack()
        ctk.CTkButton(
            donar, text="♥", width=44, height=44, font=(FUENTE, 28), fg_color="transparent",
            hover_color=self.c["card"], text_color=self.c["ok"], cursor="hand2",
            command=self.abrir_donacion,
        ).pack()

    def _mostrar(self, clave):
        for k, frame in self.paginas.items():
            frame.grid_remove()
        self.paginas[clave].grid(row=0, column=0, sticky="nsew")
        for k, b in self.nav.items():
            activo = k == clave
            b.configure(
                fg_color=self.c["card"] if activo else "transparent",
                text_color=self.c["accent"] if activo else self.c["text"],
            )
        if clave == "descargas":
            self._refrescar_historial()

    # ---------- página: DESCARGADOR ----------
    def _crear_pag_descargador(self):
        p = ctk.CTkFrame(self.contenedor, fg_color="transparent")
        self.paginas["descargar"] = p
        p.grid_columnconfigure(0, weight=1)

        self._titulo(p, "Descargador", "YouTube, TikTok, Instagram, Vimeo y más").grid(row=0, column=0, sticky="w")

        # Link
        card = self._card(p)
        card.grid(row=1, column=0, sticky="ew", pady=(14, 10))
        card.grid_columnconfigure(0, weight=1)
        self.entry = ctk.CTkEntry(
            card, placeholder_text="Pega tu link aquí...", height=44, corner_radius=10,
            fg_color=self.c["field"], border_color=self.c["btn"], font=(FUENTE, 14),
        )
        self.entry.grid(row=0, column=0, sticky="ew", padx=(16, 8), pady=16)
        self.entry.bind("<Return>", lambda e: self._descargar())
        self.entry.bind("<Control-v>", lambda e: self.after(250, self._analizar))
        self._boton_sec(card, "🔍 Analizar", self._analizar, width=120, height=44).grid(
            row=0, column=1, padx=(0, 16), pady=16)

        # Vista previa
        pv = self._card(p)
        pv.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        pv.grid_columnconfigure(1, weight=1)
        vacio = Image.new("RGB", THUMB, self.c["field"])
        self._thumb_vacia = ctk.CTkImage(light_image=vacio, dark_image=vacio, size=THUMB)
        self.lbl_thumb = ctk.CTkLabel(pv, image=self._thumb_vacia, text="🎬", compound="center",
                                      font=(FUENTE, 30), width=THUMB[0], height=THUMB[1])
        self.lbl_thumb.grid(row=0, column=0, rowspan=2, padx=16, pady=16)
        self.lbl_titulo = ctk.CTkLabel(
            pv, text="Pega un link y toca «Analizar» para ver la vista previa",
            font=(FUENTE, 14, "bold"), anchor="w", justify="left", wraplength=560,
        )
        self.lbl_titulo.grid(row=0, column=1, sticky="sw", padx=(0, 16), pady=(16, 0))
        self.lbl_meta = ctk.CTkLabel(pv, text="", font=(FUENTE, 12), text_color=self.c["muted"],
                                     anchor="w", justify="left", wraplength=560)
        self.lbl_meta.grid(row=1, column=1, sticky="nw", padx=(0, 16), pady=(2, 16))

        # Opciones
        op = self._card(p)
        op.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        self._etiqueta(op, "Formato").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 2))
        self._etiqueta(op, "Calidad de video").grid(row=0, column=1, sticky="w", padx=8, pady=(14, 2))
        self._etiqueta(op, "Calidad de MP3").grid(row=0, column=2, sticky="w", padx=8, pady=(14, 2))
        self._etiqueta(op, "Cookies (si pide login)").grid(row=0, column=3, sticky="w", padx=8, pady=(14, 2))

        self.formato = ctk.CTkSegmentedButton(
            op, values=["MP4", "MP3"], command=self._cambio_formato, width=130, height=36,
            selected_color=self.c["accent"], selected_hover_color=self.c["accent_hover"],
            unselected_color=self.c["btn"], unselected_hover_color=self.c["btn_hover"],
            fg_color=self.c["btn"], font=(FUENTE, 13, "bold"),
        )
        self.formato.set("MP4")
        self.formato.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 16))

        self.cb_video = self._menu(op, CALIDADES_VIDEO, 130)
        g = self.ajustes.get("quality")
        self.cb_video.set(g if g in CALIDADES_VIDEO else "1080p")
        self.cb_video.grid(row=1, column=1, sticky="w", padx=8, pady=(0, 16))

        self.cb_mp3 = self._menu(op, [f"{k} kbps" for k in CALIDADES_MP3], 130)
        m = str(self.ajustes.get("mp3_quality"))
        self.cb_mp3.set(f"{m} kbps" if m in CALIDADES_MP3 else "192 kbps")
        self.cb_mp3.grid(row=1, column=2, sticky="w", padx=8, pady=(0, 16))
        self.cb_mp3.configure(state="disabled")

        self.cb_cookies = self._menu(op, NAVEGADORES, 130)
        n = self.ajustes.get("cookies_browser")
        self.cb_cookies.set(n if n in NAVEGADORES else "Ninguno")
        self.cb_cookies.grid(row=1, column=3, sticky="w", padx=8, pady=(0, 16))

        # Botón descargar + progreso
        self.btn_descargar = self._boton_rojo(p, "DESCARGAR AHORA  ⬇", self._descargar, height=54)
        self.btn_descargar.grid(row=4, column=0, sticky="ew")

        self.progreso = ctk.CTkProgressBar(p, height=10, corner_radius=5, fg_color=self.c["btn"],
                                           progress_color=self.c["accent"])
        self.progreso.set(0)
        self.progreso.grid(row=5, column=0, sticky="ew", pady=(14, 4))
        self.status = ctk.CTkLabel(p, text="Listo para descargar...", font=(FUENTE, 13),
                                   text_color=self.c["muted"], wraplength=680, justify="left")
        self.status.grid(row=6, column=0, sticky="w")

        # Barra de resultado (aparece al terminar)
        self.resultado = ctk.CTkFrame(p, corner_radius=14, fg_color="#0d2a1a",
                                      border_width=1, border_color=self.c["ok"])
        self.resultado.grid(row=7, column=0, sticky="ew", pady=(10, 0))
        self.resultado.grid_columnconfigure(0, weight=1)
        self.lbl_res_nombre = ctk.CTkLabel(self.resultado, text="", font=(FUENTE, 13, "bold"),
                                           text_color=self.c["ok"], anchor="w", wraplength=480)
        self.lbl_res_nombre.grid(row=0, column=0, sticky="w", padx=16, pady=(10, 0))
        self.lbl_res_ruta = ctk.CTkLabel(self.resultado, text="", font=(FUENTE, 12),
                                         text_color=self.c["text"], anchor="w", wraplength=480)
        self.lbl_res_ruta.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 10))
        self._boton_sec(self.resultado, "📂 Abrir carpeta", self._abrir_ultima_carpeta, width=140).grid(
            row=0, column=1, rowspan=2, padx=(0, 8), pady=10)
        self._boton_sec(self.resultado, "🔎 Ver archivo", self._ver_ultimo_archivo, width=130).grid(
            row=0, column=2, rowspan=2, padx=(0, 16), pady=10)
        self.resultado.grid_remove()

    def _cambio_formato(self, valor):
        es_mp3 = valor == "MP3"
        self.cb_mp3.configure(state="normal" if es_mp3 else "disabled")
        self.cb_video.configure(state="disabled" if es_mp3 else "normal")

    # ---------- página: DESCARGAS ----------
    def _crear_pag_descargas(self):
        p = ctk.CTkFrame(self.contenedor, fg_color="transparent")
        self.paginas["descargas"] = p
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(2, weight=1)

        self._titulo(p, "Descargas", "Lo que descargaste en esta sesión").grid(row=0, column=0, sticky="w")

        top = self._card(p)
        top.grid(row=1, column=0, sticky="ew", pady=(14, 10))
        top.grid_columnconfigure(0, weight=1)
        self.lbl_carpeta = ctk.CTkLabel(top, text="", font=(FUENTE, 13), anchor="w", wraplength=560)
        self.lbl_carpeta.grid(row=0, column=0, sticky="w", padx=16, pady=14)
        self._boton_rojo(top, "📂 Abrir carpeta de descargas", self._abrir_carpeta_destino,
                         width=240, height=40).grid(row=0, column=1, padx=16, pady=14)

        self.lista = ctk.CTkScrollableFrame(p, fg_color="transparent")
        self.lista.grid(row=2, column=0, sticky="nsew")
        self.lista.grid_columnconfigure(0, weight=1)

    def _refrescar_historial(self):
        self.lbl_carpeta.configure(text=f"📂 {carpeta_destino(self.ajustes)}")
        for w in self.lista.winfo_children():
            w.destroy()
        if not self.historial:
            ctk.CTkLabel(self.lista, text="Todavía no descargaste nada.", font=(FUENTE, 13),
                         text_color=self.c["muted"]).grid(row=0, column=0, pady=30)
            return
        for i, d in enumerate(self.historial):
            fila = self._card(self.lista)
            fila.grid(row=i, column=0, sticky="ew", pady=4)
            fila.grid_columnconfigure(0, weight=1)
            icono = "🎵" if d["tipo"] == "mp3" else "🎬"
            titulo = d["titulo"] if len(d["titulo"]) < 70 else d["titulo"][:67] + "..."
            ctk.CTkLabel(fila, text=f"{icono}  {titulo}", font=(FUENTE, 13), anchor="w").grid(
                row=0, column=0, sticky="w", padx=16, pady=12)
            self._boton_sec(
                fila, "Mostrar", lambda d=d: mostrar_archivo(d["archivo"] or d["carpeta"]),
                width=90, height=32,
            ).grid(row=0, column=1, padx=16, pady=8)

    # ---------- página: CONVERTIDOR ----------
    def _crear_pag_convertidor(self):
        p = ctk.CTkFrame(self.contenedor, fg_color="transparent")
        self.paginas["convertir"] = p
        p.grid_columnconfigure(0, weight=1)

        self._titulo(p, "Convertidor", "Pasa cualquier video o audio de tu PC a MP3").grid(row=0, column=0, sticky="w")

        card = self._card(p)
        card.grid(row=1, column=0, sticky="ew", pady=(14, 10))
        card.grid_columnconfigure(0, weight=1)
        self.lbl_conv = ctk.CTkLabel(card, text="Ningún archivo elegido", font=(FUENTE, 13),
                                     text_color=self.c["muted"], anchor="w", wraplength=520)
        self.lbl_conv.grid(row=0, column=0, sticky="w", padx=16, pady=16)
        self._boton_sec(card, "📄 Elegir archivo...", self._elegir_conv, width=170).grid(
            row=0, column=1, padx=16, pady=16)

        op = self._card(p)
        op.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self._etiqueta(op, "Calidad de MP3").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 2))
        self.cb_conv = self._menu(op, [f"{k} kbps" for k in CALIDADES_MP3], 140)
        self.cb_conv.set("192 kbps")
        self.cb_conv.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 16))

        self.btn_conv = self._boton_rojo(p, "CONVERTIR A MP3  🎵", self._convertir, height=54)
        self.btn_conv.grid(row=3, column=0, sticky="ew")
        self.status_conv = ctk.CTkLabel(p, text="", font=(FUENTE, 13), text_color=self.c["muted"],
                                        wraplength=680, justify="left")
        self.status_conv.grid(row=4, column=0, sticky="w", pady=(14, 0))
        self.btn_conv_ver = self._boton_sec(p, "🔎 Ver archivo convertido",
                                            lambda: self.ultimo_conv and mostrar_archivo(self.ultimo_conv), width=220)
        self.btn_conv_ver.grid(row=5, column=0, sticky="w", pady=10)
        self.btn_conv_ver.grid_remove()

    def _elegir_conv(self):
        ruta = filedialog.askopenfilename(
            title="Elige un video o audio",
            filetypes=[("Video/Audio", "*.mp4 *.mkv *.webm *.mov *.avi *.flv *.m4a *.wav *.ogg *.opus *.aac *.mp3"),
                       ("Todos", "*.*")],
        )
        if ruta:
            self.archivo_conv = ruta
            self.lbl_conv.configure(text=ruta, text_color=self.c["text"])

    def _convertir(self):
        if not self.archivo_conv:
            self.status_conv.configure(text="⚠️ Elige un archivo primero", text_color=self.c["muted"])
            return
        entrada = self.archivo_conv
        kbps = self.cb_conv.get().split()[0]
        destino = carpeta_destino(self.ajustes)
        nombre = os.path.splitext(os.path.basename(entrada))[0]
        salida = os.path.join(destino, nombre + ".mp3")
        if os.path.abspath(salida) == os.path.abspath(entrada):
            salida = os.path.join(destino, nombre + " (convertido).mp3")

        self.btn_conv.configure(state="disabled")
        self.btn_conv_ver.grid_remove()
        self.status_conv.configure(text="⚙️ Convirtiendo...", text_color=self.c["muted"])

        def trabajo():
            try:
                os.makedirs(destino, exist_ok=True)
                to_mp3(entrada, salida, f"{kbps}k")
                self.cola.put(("conv_ok", salida))
            except Exception as e:
                self.cola.put(("conv_err", f"❌ {str(e)[:200]}"))

        threading.Thread(target=trabajo, daemon=True).start()

    # ---------- página: ACERCA DE ----------
    def _crear_pag_acerca(self):
        p = ctk.CTkFrame(self.contenedor, fg_color="transparent")
        self.paginas["acerca"] = p
        p.grid_columnconfigure(0, weight=1)

        self._titulo(p, "Acerca de", "RSV Downloader").grid(row=0, column=0, sticky="w")
        card = self._card(p)
        card.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=24, pady=24, anchor="w")
        grande = self._cargar_logo(96)
        if grande:
            ctk.CTkLabel(inner, image=grande, text="").pack(anchor="w", pady=(0, 10))
        ctk.CTkLabel(inner, text=f"RSV Downloader v{VERSION}", font=(FUENTE, 20, "bold"),
                     text_color=self.c["accent"]).pack(anchor="w")
        ctk.CTkLabel(
            inner, justify="left", font=(FUENTE, 13), text_color=self.c["text"],
            text="Descargador de videos (MP4) y música (MP3) hecho en Python por RampageSv.\n\n"
                 "Tip: si una plataforma deja de funcionar, actualiza yt-dlp:\n"
                 "pip install -U yt-dlp",
        ).pack(anchor="w", pady=(8, 16))
        self._boton_rojo(inner, "♥  Donar por PayPal", self.abrir_donacion, width=220, height=44).pack(anchor="w")

    # ---------- acciones ----------
    def _guardar_ajustes(self):
        self.ajustes["quality"] = self.cb_video.get()
        self.ajustes["mp3_quality"] = self.cb_mp3.get().split()[0]
        self.ajustes["cookies_browser"] = self.cb_cookies.get()
        try:
            save_settings(self.ajustes)
        except OSError:
            pass

    def _analizar(self):
        link = self.entry.get().strip()
        if not link:
            return
        self.lbl_titulo.configure(text="Analizando link...")
        self.lbl_meta.configure(text="", text_color=self.c["muted"])
        cookies = self.cb_cookies.get()

        def trabajo():
            try:
                self.cola.put(("preview", obtener_preview(link, cookies)))
            except Exception as e:
                self.cola.put(("preview_error", str(e)))

        threading.Thread(target=trabajo, daemon=True).start()

    def _mostrar_preview(self, d):
        self.lbl_titulo.configure(text=d["titulo"] or "No pude leer el título de este link")
        partes = [x for x in (d.get("autor"), d.get("duracion")) if x]
        if d.get("aviso"):
            self.lbl_meta.configure(text=d["aviso"], text_color="#ffb347")
        else:
            self.lbl_meta.configure(text="  ·  ".join(partes), text_color=self.c["muted"])
        if d.get("miniatura"):
            try:
                img = Image.open(io.BytesIO(d["miniatura"])).convert("RGB")
                img = ImageOps.fit(img, (THUMB[0] * 2, THUMB[1] * 2))
                self._thumb_ref = ctk.CTkImage(light_image=img, dark_image=img, size=THUMB)
                self.lbl_thumb.configure(image=self._thumb_ref, text="")
                return
            except Exception:
                pass
        self.lbl_thumb.configure(image=self._thumb_vacia, text="🎬")

    def _descargar(self):
        if self.ocupado:
            return
        link = self.entry.get().strip()
        if not link:
            self.status.configure(text="⚠️ Pega un link primero", text_color="#ffb347")
            return
        tipo = "mp3" if self.formato.get() == "MP3" else "mp4"
        self._guardar_ajustes()
        self._set_ocupado(True)
        self.resultado.grid_remove()
        self.progreso.set(0)
        self.status.configure(text=f"⏳ Iniciando descarga de {tipo.upper()}...", text_color=self.c["muted"])
        descargar(
            link, tipo, self.cb_video.get(), self.cb_mp3.get().split()[0],
            lambda k, d: self.cola.put((k, d)),
            self.cb_cookies.get(), carpeta_destino(self.ajustes),
        )

    def _set_ocupado(self, activo):
        self.ocupado = activo
        self.btn_descargar.configure(
            state="disabled" if activo else "normal",
            text="DESCARGANDO..." if activo else "DESCARGAR AHORA  ⬇",
        )

    def _descarga_lista(self, d):
        self.ultimo = d
        self.historial.insert(0, d)
        self.progreso.set(1)
        self.status.configure(text="✅ ¡Descarga completa!", text_color=self.c["ok"])
        self.lbl_res_nombre.configure(text=os.path.basename(d["archivo"]) if d["archivo"] else d["titulo"])
        self.lbl_res_ruta.configure(text=f"📂 {d['carpeta']}")
        self.resultado.grid()
        self.nav["descargas"].configure(text=f"📁   Descargas ({len(self.historial)})")

    def _abrir_ultima_carpeta(self):
        if self.ultimo:
            abrir_carpeta(self.ultimo["carpeta"])

    def _ver_ultimo_archivo(self):
        if self.ultimo:
            mostrar_archivo(self.ultimo["archivo"] or self.ultimo["carpeta"])

    def _abrir_carpeta_destino(self):
        abrir_carpeta(carpeta_destino(self.ajustes))

    def _procesar_cola(self):
        try:
            while True:
                kind, data = self.cola.get_nowait()
                if kind == "status":
                    self.status.configure(text=data)
                elif kind == "progress":
                    self.progreso.set(data)
                elif kind == "done":
                    self._descarga_lista(data)
                elif kind == "error":
                    self.status.configure(text=data, text_color="#ff6b6b")
                elif kind == "end":
                    self._set_ocupado(False)
                elif kind == "preview":
                    self._mostrar_preview(data)
                elif kind == "preview_error":
                    self.lbl_titulo.configure(text=data)
                elif kind == "conv_ok":
                    self.ultimo_conv = data
                    self.btn_conv.configure(state="normal")
                    self.status_conv.configure(text=f"✅ Listo: {data}", text_color=self.c["ok"])
                    self.btn_conv_ver.grid()
                elif kind == "conv_err":
                    self.btn_conv.configure(state="normal")
                    self.status_conv.configure(text=data, text_color="#ff6b6b")
        except queue.Empty:
            pass
        self.after(100, self._procesar_cola)

    def abrir_donacion(self):
        webbrowser.open(LINK_DONACION)

