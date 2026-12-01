"""Inicio principal de RSV Downloader. Ejecuta con: py main.py"""
import os
import sys
import traceback
import tkinter as tk
from tkinter import messagebox

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
os.chdir(BASE_DIR)


def run():
    try:
        from app.ui import RSVApp
        app = RSVApp()
        app.mainloop()
    except Exception as exc:
        traceback.print_exc()
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "RSV Downloader no pudo iniciar",
                f"{exc}\n\nDesde esta carpeta ejecuta:\npy -m pip install -r requirements.txt\n\nLuego intenta de nuevo con: py main.py",
            )
            root.destroy()
        except Exception:
            pass
        raise


if __name__ == "__main__":
    run()
