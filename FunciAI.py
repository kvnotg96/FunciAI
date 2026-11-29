# -*- coding: utf-8 -*-
"""
FunciAI — Tutor inteligente de funciones reales de variable real (interfaz en tkinter).

Ejecutar:   python FunciAI.py        (también funciona con F5 en Spyder)
Requisitos: sympy, numpy, matplotlib, scipy   (tkinter viene con Python/Anaconda)

Archivos del programa (deben estar en la misma carpeta):
    FunciAI.py        interfaz gráfica (este archivo)
    funciai_motor.py  motor simbólico-numérico: calcula y justifica cada propiedad
    funciai_tutor.py  tutor: interpreta preguntas, corrige respuestas, pistas H1–H4, modelo BKT
"""
from __future__ import annotations

import base64
import html
import io
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
from html.parser import HTMLParser
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Dict, List, Optional

import numpy as np
import sympy as sp
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure


def _reparar_fuentes() -> str:
    """Garantiza que Matplotlib tenga una fuente con la que dibujar.

    Si la instalación quedó incompleta (faltan las fuentes DejaVu de Matplotlib) o la caché de fuentes
    apunta a archivos que ya no existen, Matplotlib no puede escribir ni un número en la gráfica.
    1) se reconstruye la caché de fuentes; 2) si aún falta DejaVu, se usa una fuente del sistema
    (Segoe UI, Arial, Calibri…) también para las fórmulas.
    """
    import matplotlib
    import matplotlib.font_manager as fm

    def dejavu_ok():
        try:
            ruta = fm.fontManager.findfont("DejaVu Sans", fallback_to_default=False, rebuild_if_missing=False)
            return os.path.exists(ruta)
        except Exception:  # noqa: BLE001
            return False

    if dejavu_ok():
        return ""
    try:
        fm.fontManager = fm._load_fontmanager(try_read_cache=False)     # caché nueva
        fm.findfont = fm.fontManager.findfont
        fm.get_font_names = fm.fontManager.get_font_names
    except Exception:  # noqa: BLE001
        pass
    if dejavu_ok():
        return "Se reconstruyó la caché de fuentes de Matplotlib."
    nombres = {f.name for f in fm.fontManager.ttflist if os.path.exists(f.fname)}
    preferidas = ["Segoe UI", "Arial", "Calibri", "Tahoma", "Verdana", "Liberation Sans", "FreeSans"]
    elegida = next((n for n in preferidas if n in nombres), None) or (sorted(nombres)[0] if nombres else None)
    if elegida is None:
        return "No se encontró ninguna fuente utilizable."
    rc = matplotlib.rcParams
    rc["font.family"] = "sans-serif"
    rc["font.sans-serif"] = [elegida] + [n for n in preferidas if n in nombres and n != elegida]
    rc["mathtext.fontset"] = "custom"
    rc["mathtext.rm"] = elegida
    rc["mathtext.it"] = f"{elegida}:italic"
    rc["mathtext.bf"] = f"{elegida}:bold"
    rc["mathtext.sf"] = elegida
    try:
        rc["mathtext.fallback"] = None
    except Exception:  # noqa: BLE001
        pass
    return f"Matplotlib no tiene sus fuentes DejaVu; se usa «{elegida}»."


AVISO_FUENTES = _reparar_fuentes()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from funciai_motor import (Estudio, MotorFunciones, Propiedad, X, bonito, latex,  # noqa: E402
                           leer_funcion, parametros_de, raices_impares_reales)
from funciai_tutor import AYUDA_HTML, NOMBRES, Bitacora, Mensaje, Tutor, llm_disponible  # noqa: E402
from funciai_motor import __version__  # noqa: E402

CARPETA_REGISTROS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros")

# --------------------------------------------------------------------------------------
# Aspecto
# --------------------------------------------------------------------------------------
AZUL, AZUL2, FONDO, BLANCO, BORDE = "#1f4e9c", "#2b63c2", "#f3f6fb", "#ffffff", "#d5dbe5"
TEXTO, GRIS = "#1f2a44", "#7a8597"
COLORES = {"f": AZUL, "crece": "#1e8e3e", "decrece": "#c5221f", "pos": "#1e8e3e", "neg": "#c5221f",
           "asint": "#7b3fa0", "cero": "#e37400", "ext": "#b31412", "infl": "#0b8043", "inv": "#d81b60",
           "d1": "#8e8e8e", "tan": "#f29900", "y0": "#00796b"}
FONDO_MSG = {"tutor": "#eaf1fd", "ok": "#e1f5e6", "error": "#fde8e6", "sistema": "#fff5d9", "tu": "#dff3e6"}

EJEMPLOS = ["x^3 - 3x", "(x^2 - 1)/(x - 1)", "1/(x-2) + sqrt(x+1)", "(2x+1)/(x-3)", "x/(x^2+1)", "sqrt(4 - x^2)",
            "x e^(-x)", "ln(x^2 - 1)", "e^(-x^2)", "|x - 1| + 2", "x^(2/3)", "e^(1/x)", "sin(2x)", "tan(x)",
            "x^2/(x - 1)", "a x^2 + b x + c", "a sin(b x)", "(x - a)/(x^2 + b)", "x^3 + a x"]

CHIPS = [("Estudio completo", "estudio completo"), ("Dominio", "¿cuál es el dominio?"),
         ("Imagen", "¿cuál es la imagen?"), ("Ceros", "¿cuáles son los ceros?"),
         ("Interceptos", "¿dónde corta a los ejes?"), ("Signo", "¿dónde es positiva?"),
         ("Paridad", "¿es par o impar?"), ("Monotonía", "¿dónde crece?"),
         ("Extremos", "¿tiene máximos o mínimos?"), ("Concavidad", "¿concavidad?"),
         ("Asíntotas", "¿tiene asíntotas?"), ("Inversa", "¿tiene inversa?"),
         ("Derivada", "derivada"), ("Primitiva", "integral"), ("Pista", "pista"),
         ("Solución", "solución"), ("Ejercicio", "ponme un ejercicio"), ("Ayuda", "¿qué puedes hacer?")]

CONCEPTOS_BKT = ["dominio", "imagen", "ceros", "interceptos", "signo", "paridad", "monotonia",
                 "extremos", "concavidad", "asintotas", "inversa"]


def _nombre_corto(k: str) -> str:
    n = NOMBRES.get(k, k)
    return (n.split(" ", 1)[1] if " " in n else n).capitalize()


# --------------------------------------------------------------------------------------
# Traductor mínimo de HTML a etiquetas de tk.Text (el tutor redacta en HTML sencillo)
# --------------------------------------------------------------------------------------
class HTMLaTexto(HTMLParser):
    def __init__(self, txt: tk.Text, base: tuple):
        super().__init__(convert_charrefs=True)
        self.t, self.base = txt, base
        self.pila: List[str] = []
        self.listas: List[int] = []
        self.primera_celda = True

    def _salto(self):
        if self.t.get("end-2c") not in ("\n", ""):
            self.t.insert("end", "\n", self.base)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        estilo = a.get("style", "") or ""
        col = re.search(r"(?<![-\w])color\s*:\s*(#[0-9a-fA-F]{3,6})", estilo)
        if tag == "br":
            self.t.insert("end", "\n", self.base)
            return
        if tag in ("div", "p", "ol", "ul", "table", "h3"):
            self._salto()
        if tag == "ol":
            self.listas.append(0)
        elif tag == "ul":
            self.listas.append(-1)
        elif tag == "li":
            self._salto()
            if self.listas and self.listas[-1] >= 0:
                self.listas[-1] += 1
                self.t.insert("end", f"   {self.listas[-1]}. ", self.base + tuple(self.pila))
            else:
                self.t.insert("end", "   • ", self.base + tuple(self.pila))
        elif tag == "tr":
            self.primera_celda = True
        elif tag == "td":
            if not self.primera_celda:
                self.t.insert("end", "  →  ", self.base + tuple(self.pila))
            self.primera_celda = False
        etiqueta = {"b": "b", "strong": "b", "i": "i", "em": "i", "code": "code", "h3": "b"}.get(tag)
        if tag == "div" and "background" in estilo:
            etiqueta = "caja"
        if col:
            etiqueta = f"col{col.group(1)}"
            self.t.tag_configure(etiqueta, foreground=col.group(1))
        self.pila.append(etiqueta or "")

    def handle_endtag(self, tag):
        if tag in ("ol", "ul") and self.listas:
            self.listas.pop()
        if tag == "tr":
            self.t.insert("end", "\n", self.base)
        if tag in ("div", "p", "ol", "ul", "h3"):
            self._salto()
        if tag != "br" and self.pila:
            self.pila.pop()

    def handle_data(self, data):
        if data:
            self.t.insert("end", data, self.base + tuple(e for e in self.pila if e))


# --------------------------------------------------------------------------------------
# Gráfica dinámica
# --------------------------------------------------------------------------------------
class Grafica(ttk.Frame):
    CAPAS = [("monotonia", "Monotonía", True), ("signo", "Signo", False), ("ceros", "Ceros e interceptos", True),
             ("extremos", "Extremos", True), ("inflexion", "Inflexión", False), ("asintotas", "Asíntotas", True),
             ("derivada", "f '(x)", False), ("inversa", "Inversa", False), ("simetria", "Simetría", False),
             ("tangente", "Tangente móvil", True)]

    def __init__(self, master, al_mover=None):
        super().__init__(master, style="Tarjeta.TFrame")
        self.al_mover = al_mover or (lambda t: None)
        self.fn = self.d1n = None
        self.estudio: Optional[Estudio] = None
        self.titulo = ""
        self.xmin, self.xmax = -8.0, 8.0
        self.resaltado: Optional[str] = None
        self._tan_artistas = []
        self._anim_x: Optional[float] = None
        self._anim_id = None
        self._ylim = (-6, 6)
        self._cuadrado = None

        barra = ttk.Frame(self, style="Tarjeta.TFrame")
        barra.pack(fill="x", padx=4, pady=(4, 0))
        self.capas: Dict[str, tk.BooleanVar] = {}
        for i, (clave, txt, por_def) in enumerate(self.CAPAS):
            v = tk.BooleanVar(value=por_def)
            self.capas[clave] = v
            ttk.Checkbutton(barra, text=txt, variable=v, command=self.dibujar, style="Capa.TCheckbutton") \
                .grid(row=i // 5, column=i % 5, sticky="w", padx=3)

        dpi = max(72.0, min(200.0, self.winfo_fpixels("1i")))     # la gráfica escala con la pantalla
        self.fig = Figure(figsize=(4, 3), dpi=dpi, facecolor=BLANCO)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().configure(width=320, height=220)   # tamaño mínimo; luego se expande

        rango = ttk.Frame(self, style="Tarjeta.TFrame")
        rango.pack(side="bottom", fill="x", padx=2, pady=(0, 2))
        fila_tb = ttk.Frame(self, style="Tarjeta.TFrame")
        fila_tb.pack(side="bottom", fill="x", padx=2)
        self.toolbar = NavigationToolbar2Tk(self.canvas, fila_tb, pack_toolbar=False)
        self.toolbar.update()
        for hijo in self.toolbar.winfo_children():          # barra de Matplotlib sin el texto de coordenadas
            if isinstance(hijo, tk.Label):
                hijo.pack_forget()
        self.toolbar.pack(side="left")
        ttk.Label(rango, text=" Ver x entre", style="Tarjeta.TLabel").pack(side="left")
        self.v_min, self.v_max = tk.DoubleVar(value=self.xmin), tk.DoubleVar(value=self.xmax)
        for v in (self.v_min, self.v_max):
            sb = ttk.Spinbox(rango, from_=-1000, to=1000, increment=1, textvariable=v, width=5, command=self._rango)
            sb.bind("<Return>", lambda e: self._rango())
            sb.pack(side="left", padx=3)
            if v is self.v_min:
                ttk.Label(rango, text="a", style="Tarjeta.TLabel").pack(side="left")
        self.bt_anim = ttk.Button(rango, text="▶ Recorrer", style="AcentoP.TButton", command=self.animar)
        self.bt_anim.pack(side="left", padx=(6, 3))
        ttk.Button(rango, text="Encuadrar", style="Peque.TButton", command=self.encuadrar).pack(side="left")
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=4)
        self.canvas.mpl_connect("motion_notify_event", self._mover)
        self.dibujar()

    # ---------------------------------------------------------------- ventana
    def _rango(self):
        try:
            a, b = float(self.v_min.get()), float(self.v_max.get())
        except (tk.TclError, ValueError):
            return
        if b - a > 0.5:
            self.xmin, self.xmax = a, b
            self.dibujar()

    def encuadrar(self):
        xs = [0.0]
        if self.estudio:
            P = self.estudio.props
            if "ceros" in P:
                xs += P["ceros"].datos.get("ceros", [])
            if "extremos" in P:
                xs += [c for c, _ in P["extremos"].datos.get("max", []) + P["extremos"].datos.get("min", [])]
            if "asintotas" in P:
                xs += P["asintotas"].datos.get("verticales", [])
            if "concavidad" in P:
                xs += [c for c, _ in P["concavidad"].datos.get("inflexion", [])]
            D = P["dominio"].datos.get("conjunto") if "dominio" in P else None
            try:
                if D is not None and D.inf != -sp.oo:
                    xs.append(float(D.inf))
                if D is not None and D.sup != sp.oo:
                    xs.append(float(D.sup))
            except Exception:  # noqa: BLE001
                pass
        xs = [float(x) for x in xs if np.isfinite(float(x)) and abs(float(x)) < 1e4]
        lo, hi = min(xs), max(xs)
        ancho = max(hi - lo, 4.0)
        self.xmin, self.xmax = lo - 0.35 * ancho - 1, hi + 0.35 * ancho + 1
        self.v_min.set(round(self.xmin, 1))
        self.v_max.set(round(self.xmax, 1))
        self.dibujar()

    def fijar(self, fn, d1n, titulo: str, estudio: Optional[Estudio] = None):
        self.fn, self.d1n, self.titulo, self.estudio = fn, d1n, titulo, estudio
        self.dibujar()

    def resaltar(self, clave: Optional[str]):
        self.resaltado = clave
        mapa = {"monotonia": "monotonia", "signo": "signo", "ceros": "ceros", "interceptos": "ceros",
                "extremos": "extremos", "concavidad": "inflexion", "asintotas": "asintotas",
                "inversa": "inversa", "paridad": "simetria", "derivada": "derivada"}
        if clave in mapa:
            self.capas[mapa[clave]].set(True)
        self.dibujar()

    # ---------------------------------------------------------------- muestreo
    def _muestras(self, a, b, n=3000):
        xs = np.linspace(a, b, n)
        with np.errstate(all="ignore"):
            ys = np.asarray(self.fn(xs) if self.fn else np.full_like(xs, np.nan), dtype=float)
        if ys.shape != xs.shape:
            ys = np.full(xs.shape, float(ys)) if ys.ndim == 0 else np.full(xs.shape, np.nan)
        dy = np.abs(np.diff(ys))
        rango = np.nanpercentile(np.abs(ys[np.isfinite(ys)]), 90) if np.isfinite(ys).any() else 1
        ys[np.where(dy > max(10 * rango, 50))[0]] = np.nan
        if self.estudio and "asintotas" in self.estudio.props:
            for v in self.estudio.props["asintotas"].datos.get("verticales", []):
                ys[np.abs(xs - v) < (b - a) / n * 1.5] = np.nan
        return xs, ys

    def _evaluar(self, f, xs):
        with np.errstate(all="ignore"):
            y = np.asarray(f(xs), dtype=float)
        return np.full(np.shape(xs), float(y)) if y.ndim == 0 else y

    def _limites_y(self, ys):
        ok = ys[np.isfinite(ys)]
        if ok.size == 0:
            return (-6, 6)
        lo, hi = np.percentile(ok, 8), np.percentile(ok, 92)
        ancho = self.xmax - self.xmin
        if hi - lo > 3 * ancho:
            med = np.median(ok)
            lo, hi = max(lo, med - 1.5 * ancho), min(hi, med + 1.5 * ancho)
        extra = []
        if self.estudio:
            P = self.estudio.props
            if "extremos" in P:
                extra += [v for _, v in P["extremos"].datos.get("max", []) + P["extremos"].datos.get("min", [])]
            if "interceptos" in P and P["interceptos"].datos.get("y0") is not None:
                extra.append(P["interceptos"].datos["y0"])
            if "asintotas" in P:
                extra += [h for h, _ in P["asintotas"].datos.get("horizontales", [])]
        extra = [float(e) for e in extra if np.isfinite(float(e)) and abs(float(e)) < 1e6]
        if extra:
            lo, hi = min(lo, min(extra)), max(hi, max(extra))
        if hi - lo < 1e-6:
            lo, hi = lo - 1, hi + 1
        m = 0.25 * (hi - lo)
        return (lo - m, hi + m)

    # ---------------------------------------------------------------- dibujo
    def dibujar(self):
        ax = self.ax
        ax.clear()
        self._tan_artistas = []
        ax.axhline(0, color="#444", lw=0.9, zorder=1)
        ax.axvline(0, color="#444", lw=0.9, zorder=1)
        ax.grid(True, color="#e3e7ee", lw=0.7)
        if self.fn is None:
            ax.text(0.5, 0.5, "Escribe una función para empezar", ha="center", va="center",
                    transform=ax.transAxes, fontsize=13, color="#7a7a7a")
            self.canvas.draw_idle()
            return
        c = {k: v.get() for k, v in self.capas.items()}
        xs, ys = self._muestras(self.xmin, self.xmax)
        self._ylim = self._limites_y(ys)
        if c["inversa"]:
            xs, ys = self._muestras(min(self.xmin, self._ylim[0]), max(self.xmax, self._ylim[1]), 5000)
        P = self.estudio.props if self.estudio else {}

        if c["signo"]:
            ax.fill_between(xs, 0, ys, where=np.isfinite(ys) & (ys > 0), color=COLORES["pos"], alpha=0.12, lw=0)
            ax.fill_between(xs, 0, ys, where=np.isfinite(ys) & (ys < 0), color=COLORES["neg"], alpha=0.12, lw=0)

        if c["monotonia"] and self.d1n is not None:
            d = self._evaluar(self.d1n, xs)
            for s, col, et in ((1, COLORES["crece"], "f crece"), (-1, COLORES["decrece"], "f decrece")):
                ax.plot(xs, np.where(np.sign(np.nan_to_num(d)) == s, ys, np.nan), color=col, lw=2.6, zorder=3, label=et)
            ax.plot(xs, np.where(np.isfinite(d) & (d == 0), ys, np.nan), color="#555", lw=2.6, zorder=3)
        else:
            ax.plot(xs, ys, color=COLORES["f"], lw=2.4, zorder=3, label="f(x)")

        if c["derivada"] and self.d1n is not None:
            ax.plot(xs, self._evaluar(self.d1n, xs), color=COLORES["d1"], lw=1.4, ls="--", zorder=2, label="f '(x)")

        if c["inversa"]:
            lim = max(abs(self.xmin), abs(self.xmax), abs(self._ylim[0]), abs(self._ylim[1]))
            ax.plot([-lim, lim], [-lim, lim], color="#9e9e9e", lw=1, ls=":", zorder=1, label="y = x")
            inv = P.get("inversa")
            if inv is not None and inv.datos.get("global") is not None:
                xs2, ys2 = self._muestras(-3 * lim, 3 * lim, 6000)
                ax.plot(ys2, xs2, color=COLORES["inv"], lw=2, zorder=2, label="f⁻¹ (reflexión)")
            elif inv is not None and inv.datos.get("ramas"):
                (u, v), _ = inv.datos["ramas"][0]
                msk = (xs > (u if np.isfinite(u) else -np.inf)) & (xs < (v if np.isfinite(v) else np.inf))
                ax.plot(ys[msk], xs[msk], color=COLORES["inv"], lw=2, zorder=2, label="f⁻¹ de un tramo")
                ax.plot(ys[~msk], xs[~msk], color=COLORES["inv"], lw=1, ls=":", alpha=0.6, zorder=2)
            else:
                ax.plot(ys, xs, color=COLORES["inv"], lw=1.2, ls=":", alpha=0.7, zorder=2, label="reflexión de f")
            self._cuadrado = (min(self._ylim[0], self.xmin), max(self._ylim[1], self.xmax))

        if c["simetria"]:
            tipo = P["paridad"].datos.get("tipo") if "paridad" in P else None
            esp = self._evaluar(self.fn, -xs)
            if tipo == "impar":
                ax.plot(xs, -esp, color="#ff9800", lw=5, alpha=0.25, zorder=2, label="−f(−x)")
            else:
                ax.plot(xs, esp, color="#ff9800", lw=5, alpha=0.25, zorder=2, label="f(−x)")

        if c["asintotas"] and "asintotas" in P:
            A = P["asintotas"].datos
            for v in A.get("verticales", []):
                ax.axvline(v, color=COLORES["asint"], ls="--", lw=1.4, zorder=2)
                ax.annotate(f"x = {v:.4g}", (v, self._ylim[1]), xytext=(4, -14), textcoords="offset points",
                            color=COLORES["asint"], fontsize=9)
            for h, _ in A.get("horizontales", []):
                ax.axhline(h, color=COLORES["asint"], ls="--", lw=1.4, zorder=2)
                ax.annotate(f"y = {h:.4g}", (self.xmax, h), xytext=(-60, 4), textcoords="offset points",
                            color=COLORES["asint"], fontsize=9)
            for m, n, _ in A.get("oblicuas", []):
                ax.plot(xs, m * xs + n, color=COLORES["asint"], ls="--", lw=1.4, zorder=2)
            for cx, cy in A.get("huecos", []):
                ax.plot([cx], [cy], "o", mfc="white", mec=COLORES["f"], mew=2, ms=8, zorder=6)

        if c["ceros"]:
            if "ceros" in P:
                zs = [z for z in P["ceros"].datos.get("ceros", []) if self.xmin <= z <= self.xmax]
                if zs:
                    ax.plot(zs, [0] * len(zs), "o", color=COLORES["cero"], ms=8, zorder=6, label="ceros")
            if "interceptos" in P and P["interceptos"].datos.get("y0") is not None:
                ax.plot([0], [P["interceptos"].datos["y0"]], "s", color=COLORES["y0"], ms=8, zorder=6, label="corte eje Y")

        if c["extremos"] and "extremos" in P:
            E = P["extremos"].datos
            for (x0, y0) in E.get("max", []):
                if self.xmin <= x0 <= self.xmax:
                    ax.plot([x0], [y0], "^", color=COLORES["ext"], ms=11, zorder=7)
                    ax.annotate(f"máx ({x0:.3g}, {y0:.3g})", (x0, y0), xytext=(6, 8), textcoords="offset points",
                                fontsize=9, color=COLORES["ext"])
            for (x0, y0) in E.get("min", []):
                if self.xmin <= x0 <= self.xmax:
                    ax.plot([x0], [y0], "v", color=COLORES["ext"], ms=11, zorder=7)
                    ax.annotate(f"mín ({x0:.3g}, {y0:.3g})", (x0, y0), xytext=(6, -14), textcoords="offset points",
                                fontsize=9, color=COLORES["ext"])

        if c["inflexion"] and "concavidad" in P:
            for (x0, y0) in P["concavidad"].datos.get("inflexion", []):
                if self.xmin <= x0 <= self.xmax:
                    ax.plot([x0], [y0], "D", color=COLORES["infl"], ms=7, zorder=7, label="inflexión")

        if self.resaltado == "dominio" and "dominio" in P:
            self._sombrear(P["dominio"].datos.get("conjunto"), "x")
        if self.resaltado == "imagen" and "imagen" in P:
            self._sombrear(P["imagen"].datos.get("conjunto"), "y")

        if c["inversa"] and self._cuadrado:
            lo, hi = self._cuadrado
            ax.set_xlim(lo, hi)
            ax.set_ylim(lo, hi)
            ax.set_aspect("equal", adjustable="box")
            self._cuadrado = None
        else:
            ax.set_aspect("auto")
            ax.set_xlim(self.xmin, self.xmax)
            ax.set_ylim(*self._ylim)
        ax.set_title(self.titulo, fontsize=12, color=AZUL)
        ax.set_xlabel("x")
        ax.set_ylabel("y")
        h, l = ax.get_legend_handles_labels()
        if h:
            vis = dict(zip(l, h))
            ax.legend(vis.values(), vis.keys(), loc="best", fontsize=8, framealpha=0.85)
        try:
            self.fig.tight_layout()
        except Exception:  # noqa: BLE001
            pass
        self.canvas.draw_idle()

    def _sombrear(self, S, eje):
        if S is None:
            return
        partes = [S] if isinstance(S, sp.Interval) else list(getattr(S, "args", [S]))
        trozos = []
        for I in partes:
            if isinstance(I, sp.Interval):
                trozos.append((-1e9 if I.start == -sp.oo else float(I.start), 1e9 if I.end == sp.oo else float(I.end)))
        if S == sp.S.Reals:
            trozos = [(-1e9, 1e9)]
        for a, b in trozos:
            if eje == "x":
                self.ax.axvspan(max(a, self.xmin), min(b, self.xmax), color=AZUL, alpha=0.08, zorder=0)
                self.ax.plot([max(a, self.xmin), min(b, self.xmax)], [0, 0], color=AZUL, lw=6, alpha=0.5, zorder=4)
            else:
                self.ax.axhspan(max(a, self._ylim[0]), min(b, self._ylim[1]), color="#d81b60", alpha=0.08, zorder=0)
                self.ax.plot([0, 0], [max(a, self._ylim[0]), min(b, self._ylim[1])], color="#d81b60", lw=6,
                             alpha=0.5, zorder=4)

    # ---------------------------------------------------------------- tangente y animación
    def _tangente(self, x0) -> str:
        for a in self._tan_artistas:
            try:
                a.remove()
            except Exception:  # noqa: BLE001
                pass
        self._tan_artistas = []
        if self.fn is None or self.d1n is None:
            return ""
        y0 = float(self._evaluar(self.fn, np.array([x0]))[0])
        m = float(self._evaluar(self.d1n, np.array([x0]))[0])
        if not np.isfinite(y0):
            self.canvas.draw_idle()
            return f"x = {x0:.4g}: fuera del dominio"
        txt = f"x = {x0:.4g}    f(x) = {y0:.5g}"
        ver = self.capas["tangente"].get()
        if np.isfinite(m):
            txt += f"    f '(x) = {m:.4g}  →  " + ("crece" if m > 1e-9 else "decrece" if m < -1e-9 else "tangente horizontal")
            if ver:
                w = (self.xmax - self.xmin) * 0.18
                xt = np.array([x0 - w, x0 + w])
                self._tan_artistas += self.ax.plot(xt, y0 + m * (xt - x0), color=COLORES["tan"], lw=2, zorder=8)
        if ver:
            self._tan_artistas += self.ax.plot([x0], [y0], "o", color=COLORES["tan"], ms=8, zorder=9)
            self._tan_artistas.append(self.ax.annotate(
                f"({x0:.3g}, {y0:.3g})", (x0, y0), xytext=(8, 8), textcoords="offset points", fontsize=9,
                color="#a05a00", bbox=dict(boxstyle="round,pad=0.2", fc="#fff6e0", ec="#f2c46d")))
        self.canvas.draw_idle()
        return txt

    def _mover(self, ev):
        if ev.inaxes != self.ax or ev.xdata is None or self._anim_id is not None:
            return
        if self.toolbar.mode:          # no interferir con el zoom o el desplazamiento
            return
        self.al_mover(self._tangente(ev.xdata))

    def animar(self):
        if self._anim_id is not None:
            self._parar_anim()
            return
        self._anim_x = self.xmin
        self.bt_anim.configure(text="■ Detener")
        self._paso()

    def _parar_anim(self):
        if self._anim_id is not None:
            self.after_cancel(self._anim_id)
        self._anim_id = None
        self.bt_anim.configure(text="▶ Recorrer")

    def _paso(self):
        self._anim_x += (self.xmax - self.xmin) / 220
        if self._anim_x > self.xmax:
            self._anim_id = None
            self._parar_anim()
            return
        self.al_mover(self._tangente(self._anim_x))
        self._anim_id = self.after(40, self._paso)


# --------------------------------------------------------------------------------------
# Ventana principal
# --------------------------------------------------------------------------------------
class FunciAI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"FunciAI {__version__} — Tutor inteligente de funciones reales de variable real")
        self.configure(bg=FONDO)
        self._ajustar_a_pantalla()
        self._estilos()
        self.tutor = Tutor()
        try:
            self.tutor.bitacora = Bitacora(os.path.join(CARPETA_REGISTROS, "bitacora_funciai.csv"))
        except OSError:
            self.tutor.bitacora = None
        self.gen = 0
        self.cola: "queue.Queue" = queue.Queue()
        self.expr_param: Optional[sp.Expr] = None
        self.valores_param: Dict[str, float] = {}
        self.prop_activa: Optional[str] = None
        self._est_parcial = Estudio(sp.Integer(0))
        self._debounce = None
        self._silencioso = False
        self._img_formula = None
        self.t_inicio = 0.0
        self._construir()
        self.chat_sistema(AYUDA_HTML)
        self.entrada_f.insert(0, "x^3 - 3x")
        self._errores_vistos = set()
        self.report_callback_exception = self._error_tk
        self.after(80, self._revisar_cola)
        self.after(400, self._autodiagnostico)
        if AVISO_FUENTES:
            self.after(500, lambda: self.chat_sistema(f"Nota técnica: {html.escape(AVISO_FUENTES)}", "sistema"))
        self.after(150, self.estudiar)
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

    # ---------------------------------------------------------------- diagnóstico de Matplotlib
    def _error_tk(self, tipo, valor, tb):
        import traceback
        traceback.print_exception(tipo, valor, tb)
        self._avisar_grafico(valor)

    def _avisar_grafico(self, e):
        clave = f"{type(e).__name__}: {e}"
        if clave in self._errores_vistos:
            return
        self._errores_vistos.add(clave)
        import matplotlib
        self.chat_sistema(
            "<b>No se puede dibujar la gráfica.</b> Matplotlib dio este error:<br>"
            f"<code>{html.escape(clave[:400])}</code><br>"
            f"Versión instalada: <code>{html.escape(matplotlib.__version__)}</code> en "
            f"<code>{html.escape(os.path.dirname(matplotlib.__file__))}</code><br>"
            "Casi siempre es una instalación de Matplotlib a medias. Cierra Spyder por completo y, en Anaconda "
            "Prompt, ejecuta:<br><code>pip install --force-reinstall --no-deps matplotlib</code>", "error")

    def _autodiagnostico(self):
        """Comprueba que Matplotlib pueda dibujar (Agg) y pasar la imagen a la ventana (TkAgg)."""
        try:
            fig = Figure(figsize=(1, 1), dpi=50)
            fig.add_subplot(111).plot([0, 1], [0, 1])
            buf = io.BytesIO()
            fig.savefig(buf, format="png")
            tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
            self.grafica.canvas.draw()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            self._avisar_grafico(e)

    # ---------------------------------------------------------------- pantalla
    def _ajustar_a_pantalla(self):
        """Adapta tamaños a la pantalla real (portátiles de 1366×768, escalado de Windows del 125 % o 150 %)."""
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        escala = max(1.0, self.winfo_fpixels("1i") / 96.0)
        self.compacto = (sh / escala) < 900 or (sw / escala) < 1500
        self.f = 9 if self.compacto else 10                   # tamaño base de letra
        self.minsize(min(900, sw - 40), min(560, sh - 80))
        self.geometry(f"{int(sw * 0.96)}x{int(sh * 0.88)}+{int(sw * 0.02)}+10")
        try:
            self.state("zoomed")                              # Windows: ventana maximizada
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)              # Linux
            except tk.TclError:
                pass

    # ---------------------------------------------------------------- estilos
    def _estilos(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        base = ("Segoe UI", self.f)
        s.configure(".", background=FONDO, font=base, foreground=TEXTO)
        s.configure("TFrame", background=FONDO)
        s.configure("Tarjeta.TFrame", background=BLANCO)
        s.configure("Tarjeta.TLabel", background=BLANCO)
        s.configure("Titulo.TLabel", background=BLANCO, foreground=AZUL, font=("Segoe UI", self.f, "bold"))
        s.configure("Gris.TLabel", background=BLANCO, foreground=GRIS, font=("Segoe UI", self.f-2))
        s.configure("Estado.TLabel", background="#e6ecf5", foreground="#33415c", padding=(8, 3))
        s.configure("TButton", background=AZUL, foreground="white", borderwidth=0, padding=(10, 5),
                    font=("Segoe UI", self.f, "bold"))
        s.map("TButton", background=[("active", AZUL2), ("disabled", "#9fb0cc")])
        s.configure("Acento.TButton", background="#0b8043")
        s.map("Acento.TButton", background=[("active", "#11a055")])
        s.configure("Peque.TButton", padding=(6, 3), font=("Segoe UI", self.f-1, "bold"))
        s.configure("AcentoP.TButton", background="#0b8043", padding=(6, 3), font=("Segoe UI", self.f-1, "bold"))
        s.map("AcentoP.TButton", background=[("active", "#11a055")])
        s.configure("Modo.TButton", background="#0b8043")
        s.map("Modo.TButton", background=[("active", "#11a055")])
        s.configure("ModoOff.TButton", background="#8a5a00")
        s.map("ModoOff.TButton", background=[("active", "#a86f00")])
        s.configure("Chip.TButton", background="#e8eefb", foreground=AZUL, padding=(6, 2),
                    font=("Segoe UI", self.f-1), borderwidth=1)
        s.map("Chip.TButton", background=[("active", "#d3e0fb")])
        s.configure("Capa.TCheckbutton", background=BLANCO, font=("Segoe UI", self.f-1))
        s.configure("TCheckbutton", background=FONDO)
        s.configure("Tarjeta.TLabelframe", background=BLANCO, bordercolor=BORDE)
        s.configure("Tarjeta.TLabelframe.Label", background=BLANCO, foreground=AZUL, font=("Segoe UI", self.f, "bold"))
        s.configure("Horizontal.TProgressbar", troughcolor="#eef2f8", background="#1e8e3e", thickness=10)
        s.configure("Estudio.Horizontal.TProgressbar", background=AZUL, thickness=8)

    # ---------------------------------------------------------------- construcción
    def _construir(self):
        # Barra de estado primero (abajo), para que nunca quede fuera de la ventana
        self.estado = ttk.Label(self, text="Pasa el ratón sobre la gráfica para ver f(x), f '(x) y la recta tangente.",
                                style="Estado.TLabel", anchor="w")
        self.estado.pack(fill="x", side="bottom")

        # Barra superior
        top = ttk.Frame(self, padding=(8, 6, 8, 2))
        top.pack(fill="x")
        ttk.Label(top, text="f(x) =", font=("Cambria", self.f+5, "bold"), foreground=AZUL).pack(side="left")
        self.entrada_f = ttk.Entry(top, font=("Consolas", self.f+3), width=24)
        self.entrada_f.pack(side="left", fill="x", expand=True, padx=6, ipady=2)
        self.entrada_f.bind("<Return>", lambda e: self.estudiar())
        ttk.Button(top, text="Estudiar", command=self.estudiar).pack(side="left")
        self.cb_ej = ttk.Combobox(top, values=EJEMPLOS, state="readonly", width=16)
        self.cb_ej.set("Ejemplos…")
        self.cb_ej.bind("<<ComboboxSelected>>", self._ejemplo)
        self.cb_ej.pack(side="left", padx=6)
        self.bt_modo = ttk.Button(top, text="Modo: Tutor", style="Modo.TButton", command=self._cambiar_modo)
        self.bt_modo.pack(side="left")
        self.bt_ampliar = ttk.Button(top, text="⛶ Ampliar gráfica", command=self._ampliar)
        self.bt_ampliar.pack(side="left", padx=6)
        self.v_llm = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(top, text="Redacción IA", variable=self.v_llm,
                             command=lambda: setattr(self.tutor, "usar_llm", self.v_llm.get()))
        cb.pack(side="left", padx=(0, 6))
        if llm_disponible() is None:
            cb.state(["disabled"])
        ttk.Button(top, text="Informe", command=self.exportar).pack(side="left")
        ttk.Button(top, text="Participante", command=self._participante).pack(side="left", padx=(6, 0))

        # Fórmula y parámetros
        fila2 = ttk.Frame(self, padding=(8, 0, 8, 2))
        fila2.pack(fill="x")
        self.lbl_formula = tk.Label(fila2, bg=FONDO, anchor="w")
        self.lbl_formula.pack(side="left", fill="x", expand=True)
        self.caja_param = ttk.LabelFrame(fila2, text="Parámetros (mueve los deslizadores)", style="Tarjeta.TLabelframe",
                                         padding=4)

        # Zona principal: chat | gráfica | propiedades
        self.div = div = ttk.PanedWindow(self, orient="horizontal")
        div.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        # --- Chat
        self.izq = izq = ttk.LabelFrame(div, text="Conversación con FunciAI", style="Tarjeta.TLabelframe", padding=4)
        fila = ttk.Frame(izq, style="Tarjeta.TFrame")          # entrada abajo: se empaqueta primero
        fila.pack(side="bottom", fill="x", pady=(3, 0))
        self.entrada_chat = ttk.Entry(fila, font=("Segoe UI", self.f+1))
        self.entrada_chat.pack(side="left", fill="x", expand=True, ipady=2)
        self.entrada_chat.bind("<Return>", lambda e: self.enviar(self.entrada_chat.get()))
        ttk.Button(fila, text="Enviar", command=lambda: self.enviar(self.entrada_chat.get())).pack(side="left", padx=(4, 0))
        chips = ttk.Frame(izq, style="Tarjeta.TFrame")
        chips.pack(side="bottom", fill="x", pady=(4, 0))
        self._chips = [ttk.Button(chips, text=t, style="Chip.TButton", command=lambda q=q: self.enviar(q))
                       for t, q in CHIPS]
        self._chips_cols = 0
        chips.bind("<Configure>", lambda e: self._acomodar_chips(chips, e.width))
        marco_chat = ttk.Frame(izq, style="Tarjeta.TFrame")
        marco_chat.pack(fill="both", expand=True)
        self.chat = tk.Text(marco_chat, wrap="word", bg=BLANCO, fg=TEXTO, relief="flat", font=("Segoe UI", self.f),
                            padx=4, pady=4, cursor="arrow", spacing1=1, spacing3=1, width=34, height=6)
        sb = ttk.Scrollbar(marco_chat, command=self.chat.yview)
        self.chat.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.chat.pack(side="left", fill="both", expand=True)
        self._tags_texto(self.chat)
        for k, col in FONDO_MSG.items():
            self.chat.tag_configure("m_" + k, background=col, lmargin1=8, lmargin2=8, rmargin=24)
        self.chat.tag_configure("m_tu", justify="right", lmargin1=40, lmargin2=40, rmargin=4)
        self.chat.tag_configure("quien", foreground=GRIS, font=("Segoe UI", self.f-2, "bold"), spacing1=6)
        self.chat.tag_configure("quien_tu", foreground=GRIS, font=("Segoe UI", self.f-2, "bold"), spacing1=6, justify="right")
        self.chat.configure(state="disabled")
        div.add(izq, weight=3)

        # --- Gráfica
        centro = ttk.LabelFrame(div, text="Gráfica dinámica", style="Tarjeta.TLabelframe", padding=2)
        self.grafica = Grafica(centro, al_mover=lambda t: self.estado.configure(text=t))
        self.grafica.pack(fill="both", expand=True)
        div.add(centro, weight=6)

        # --- Propiedades y progreso, en pestañas para ahorrar altura
        self.der = der = ttk.Notebook(div)
        cp = ttk.Frame(der, style="Tarjeta.TFrame", padding=4)
        der.add(cp, text="Propiedades")
        self.lbl_estudio = ttk.Label(cp, text="", style="Gris.TLabel")
        self.lbl_estudio.pack(side="bottom", anchor="w")
        self.barra_estudio = ttk.Progressbar(cp, maximum=len(MotorFunciones.ORDEN), style="Estudio.Horizontal.TProgressbar")
        self.barra_estudio.pack(side="bottom", fill="x", pady=(3, 0))
        marco_p = ttk.Frame(cp, style="Tarjeta.TFrame")
        marco_p.pack(fill="both", expand=True)
        self.panel = tk.Text(marco_p, wrap="word", bg=BLANCO, fg=TEXTO, relief="flat", font=("Segoe UI", self.f),
                             padx=4, pady=4, cursor="arrow", width=30, height=6)
        sbp = ttk.Scrollbar(marco_p, command=self.panel.yview)
        self.panel.configure(yscrollcommand=sbp.set, state="disabled")
        sbp.pack(side="right", fill="y")
        self.panel.pack(side="left", fill="both", expand=True)
        self.panel.tag_configure("espera", foreground="#9aa5b5")
        self.panel.tag_configure("exacto", foreground="#1e6b34", font=("Segoe UI", self.f, "bold"))
        self.panel.tag_configure("aprox", foreground="#a35b00", font=("Segoe UI", self.f, "bold"))
        self.panel.tag_configure("res", lmargin1=16, lmargin2=16, spacing3=5)
        self.panel.tag_configure("activa", background="#e3ecff")
        self.panel.tag_configure("nota", foreground=GRIS, font=("Segoe UI", self.f-2))

        cb = ttk.Frame(der, style="Tarjeta.TFrame", padding=8)
        der.add(cb, text="Mi progreso (BKT)")
        self.barras_bkt: Dict[str, tuple] = {}
        for n, k in enumerate(CONCEPTOS_BKT):
            ttk.Label(cb, text=_nombre_corto(k), style="Tarjeta.TLabel", font=("Segoe UI", self.f-1)).grid(row=n, column=0, sticky="w")
            pb = ttk.Progressbar(cb, maximum=100, value=20, length=120)
            pb.grid(row=n, column=1, sticky="ew", padx=6, pady=2)
            lb = ttk.Label(cb, text="20 %", style="Gris.TLabel", width=5)
            lb.grid(row=n, column=2)
            self.barras_bkt[k] = (pb, lb)
        cb.columnconfigure(1, weight=1)
        ttk.Label(cb, text="Probabilidad estimada de que domines cada concepto.\nSube con tus respuestas correctas.",
                  style="Gris.TLabel").grid(row=len(CONCEPTOS_BKT), column=0, columnspan=3, sticky="w", pady=(8, 0))
        div.add(der, weight=3)
        self._ampliada = False
        self.after(250, self._repartir)

    def _acomodar_chips(self, marco, ancho):
        """Reparte los botones rápidos en tantas columnas como quepan sin cortar el texto."""
        cols = max(2, min(6, ancho // max(1, int(8.2 * (self.f + 1)) + 14)))
        if cols == self._chips_cols:
            return
        self._chips_cols = cols
        for c in range(8):
            marco.columnconfigure(c, weight=0, uniform="")
        for n, b in enumerate(self._chips):
            b.grid(row=n // cols, column=n % cols, sticky="ew", padx=1, pady=1)
        for c in range(cols):
            marco.columnconfigure(c, weight=1, uniform="chips")

    def _repartir(self):
        """Reparte el ancho: 28 % chat, 46 % gráfica, 26 % propiedades."""
        self.update_idletasks()
        w = self.div.winfo_width()
        if w < 200:
            self.after(250, self._repartir)
            return
        try:
            self.div.sashpos(0, int(w * 0.28))
            self.div.sashpos(1, int(w * 0.74))
        except tk.TclError:
            pass

    def _ampliar(self):
        """Oculta o muestra el chat y las propiedades para ver la gráfica en grande."""
        if self._ampliada:
            self.div.insert(0, self.izq, weight=3)
            self.div.add(self.der, weight=3)
            self.bt_ampliar.configure(text="⛶ Ampliar gráfica")
            self.after(100, self._repartir)
        else:
            self.div.forget(self.izq)
            self.div.forget(self.der)
            self.bt_ampliar.configure(text="⛶ Ver paneles")
        self._ampliada = not self._ampliada

    def _tags_texto(self, t: tk.Text):
        t.tag_configure("b", font=("Segoe UI", self.f, "bold"))
        t.tag_configure("i", font=("Segoe UI", self.f, "italic"))
        t.tag_configure("code", font=("Consolas", self.f), foreground="#8b1e3f")
        t.tag_configure("caja", background="#dde9ff", lmargin1=22, lmargin2=22)

    # ---------------------------------------------------------------- chat
    def _escribir(self, quien: str, cuerpo_html: str, tipo: str):
        t = self.chat
        t.configure(state="normal")
        if tipo == "tu":
            t.insert("end", "Tú\n", ("quien_tu",))
        else:
            t.insert("end", quien + "\n", ("quien",))
        HTMLaTexto(t, ("m_" + tipo,)).feed(cuerpo_html)
        if t.get("end-2c") != "\n":
            t.insert("end", "\n", ("m_" + tipo,))
        t.tag_raise("caja")
        t.tag_raise("b"); t.tag_raise("i"); t.tag_raise("code")
        t.configure(state="disabled")
        t.see("end")

    def chat_estudiante(self, texto: str):
        self._escribir("Tú", html.escape(texto), "tu")

    def chat_sistema(self, h: str, tipo: str = "tutor"):
        self._escribir("FunciAI", h, tipo if tipo in FONDO_MSG else "tutor")

    def enviar(self, texto: str):
        texto = (texto or "").strip()
        if not texto:
            return
        self.entrada_chat.delete(0, "end")
        self.chat_estudiante(texto)
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            for m in self.tutor.responder(texto):
                self._mostrar(m)
        except Exception as e:  # noqa: BLE001
            self.chat_sistema(f"Ocurrió un problema al procesar la pregunta: {html.escape(str(e))}", "error")
        finally:
            self.config(cursor="")
        self._refrescar_bkt()

    def _mostrar(self, m: Mensaje):
        self.chat_sistema(m.html, m.tipo)
        if m.nueva_funcion:
            self.entrada_f.delete(0, "end")
            self.entrada_f.insert(0, m.nueva_funcion)
            self.estudiar(silencioso=True)
        if m.resaltar:
            self.grafica.resaltar(m.resaltar)
            if m.resaltar in MotorFunciones.ORDEN:
                self.prop_activa = m.resaltar
                self._pintar_propiedades()

    def _refrescar_bkt(self):
        for k, (pb, lb) in self.barras_bkt.items():
            v = int(round(self.tutor.estado(k).p_Kn * 100))
            pb.configure(value=v)
            lb.configure(text=f"{v} %")

    def _cambiar_modo(self):
        self.tutor.modo_tutor = not self.tutor.modo_tutor
        self.tutor.pendiente = None
        if self.tutor.modo_tutor:
            self.bt_modo.configure(text="Modo: Tutor", style="Modo.TButton")
            self.chat_sistema("Modo tutor: te pregunto primero y te doy pistas graduadas.", "sistema")
        else:
            self.bt_modo.configure(text="Modo: Solución", style="ModoOff.TButton")
            self.chat_sistema("Modo solución: respondo directamente, con todos los pasos.", "sistema")

    def _ejemplo(self, _e=None):
        f = self.cb_ej.get()
        self.cb_ej.set("Ejemplos…")
        self.entrada_f.delete(0, "end")
        self.entrada_f.insert(0, f)
        self.estudiar()

    # ---------------------------------------------------------------- fórmula y parámetros
    def _formula(self, expr):
        try:
            fig = Figure(figsize=(7, 0.5), dpi=self.winfo_fpixels("1i"))
            fig.patch.set_facecolor(FONDO)
            fig.text(0.005, 0.5, f"$f(x) = {latex(expr)}$", fontsize=(13 if self.compacto else 15), va="center", color=TEXTO)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", facecolor=FONDO, bbox_inches="tight", pad_inches=0.05)
            self._img_formula = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
            self.lbl_formula.configure(image=self._img_formula, text="")
        except Exception as e:  # noqa: BLE001
            self._avisar_grafico(e)
            self._img_formula = None
            self.lbl_formula.configure(image="", text="f(x) = " + bonito(expr), font=("Cambria", self.f+4))

    def estudiar(self, silencioso: bool = False):
        texto = self.entrada_f.get().strip()
        if not texto:
            return
        try:
            expr = leer_funcion(texto)
        except Exception as e:  # noqa: BLE001
            self.chat_sistema(f"No pude leer la función: {html.escape(str(e))}. Usa ^ para potencias, sqrt( ), "
                              "ln( ), e^( ), |x|, sin( ), y * o un espacio para multiplicar.", "error")
            return
        self.expr_param = expr
        params = parametros_de(expr)
        self._crear_deslizadores(params)
        if not silencioso:
            extra = (" con " + ", ".join(f"{p.name} = {self.valores_param[p.name]:g}" for p in params)) if params else ""
            self.chat_sistema(f"Estudiando <b>f(x) = {html.escape(bonito(expr))}</b>{extra}…", "sistema")
        self._estudiar_actual(silencioso)

    def _crear_deslizadores(self, params):
        for w in self.caja_param.winfo_children():
            w.destroy()
        if params:
            self.caja_param.pack(side="right", padx=(8, 0))
        else:
            self.caja_param.pack_forget()
        nuevos = {}
        for i, p in enumerate(params):
            val = self.valores_param.get(p.name, 1.0)
            nuevos[p.name] = val
            lab = ttk.Label(self.caja_param, text=f"{p.name} = {val:g}", width=8, style="Tarjeta.TLabel",
                            font=("Consolas", self.f, "bold"))
            var = tk.DoubleVar(value=val)
            esc = ttk.Scale(self.caja_param, from_=-5, to=5, variable=var, length=170,
                            command=lambda v, n=p.name, l=lab: self._mover_param(n, float(v), l))
            lab.grid(row=i // 2, column=(i % 2) * 2, padx=(6, 2))
            esc.grid(row=i // 2, column=(i % 2) * 2 + 1, padx=(0, 10))
        self.valores_param = nuevos

    def _mover_param(self, nombre, valor, etiqueta):
        valor = round(valor * 10) / 10
        if self.valores_param.get(nombre) == valor:
            return
        self.valores_param[nombre] = valor
        etiqueta.configure(text=f"{nombre} = {valor:g}")
        expr = self._expr_concreta()
        fn = MotorFunciones._numerica(raices_impares_reales(expr))
        d1 = MotorFunciones._numerica(raices_impares_reales(sp.diff(expr, X)))
        self.grafica.fijar(fn, d1, f"f(x) = {bonito(expr)}", None)      # respuesta inmediata
        self._formula(expr)
        if self._debounce is not None:
            self.after_cancel(self._debounce)
        self._debounce = self.after(650, lambda: self._estudiar_actual(True))   # estudio completo al soltar

    def _expr_concreta(self) -> sp.Expr:
        sub = {s: sp.nsimplify(self.valores_param.get(s.name, 1.0)) for s in parametros_de(self.expr_param)}
        return sp.simplify(self.expr_param.subs(sub)) if sub else self.expr_param

    # ---------------------------------------------------------------- estudio en segundo plano
    def _estudiar_actual(self, silencioso: bool = False):
        self._debounce = None
        self._silencioso = silencioso
        self.grafica.resaltado = None
        expr = self._expr_concreta()
        self._formula(expr)
        self.gen += 1
        gen = self.gen
        self.prop_activa = None
        self.tutor.estudio = self.tutor.motor = self.tutor.pendiente = None
        fn = MotorFunciones._numerica(raices_impares_reales(expr))
        d1 = MotorFunciones._numerica(raices_impares_reales(sp.diff(expr, X)))
        self.grafica.fijar(fn, d1, f"f(x) = {bonito(expr)}", None)
        self._est_parcial = Estudio(expr, f_num=fn, d1_num=d1)
        self._pintar_propiedades()
        self.barra_estudio.configure(value=0)
        self.lbl_estudio.configure(text="Analizando…")
        self.t_inicio = time.time()

        def trabajo():
            try:
                m = MotorFunciones(expr)
                est = m.estudio(al_terminar=lambda p: self.cola.put(("prop", gen, p)))
                self.cola.put(("listo", gen, (m, est)))
            except Exception as e:  # noqa: BLE001
                self.cola.put(("error", gen, f"{type(e).__name__}: {e}"))

        threading.Thread(target=trabajo, daemon=True).start()

    def _revisar_cola(self):
        try:
            while True:
                tipo, gen, dato = self.cola.get_nowait()
                if gen != self.gen:
                    continue
                if tipo == "prop":
                    self._llega_propiedad(dato)
                elif tipo == "listo":
                    self._estudio_listo(*dato)
                else:
                    self.chat_sistema(f"No pude completar el estudio: {html.escape(dato)}", "error")
        except queue.Empty:
            pass
        self.after(60, self._revisar_cola)

    def _llega_propiedad(self, p: Propiedad):
        self.barra_estudio.configure(value=float(self.barra_estudio["value"]) + 1)
        self.lbl_estudio.configure(text=f"Analizando… {int(self.barra_estudio['value'])}/{len(MotorFunciones.ORDEN)}")
        self._est_parcial.props[p.clave] = p
        self._pintar_propiedades()
        self.grafica.estudio = self._est_parcial
        if p.clave in ("asintotas", "extremos", "ceros", "concavidad", "inversa"):
            self.grafica.dibujar()

    def _estudio_listo(self, motor, est):
        self.tutor.motor, self.tutor.estudio = motor, est
        self.barra_estudio.configure(value=len(MotorFunciones.ORDEN))
        dur = time.time() - self.t_inicio
        self.lbl_estudio.configure(text=f"Estudio completo en {dur:.1f} s")
        self.tutor._log("estudio", segundos_respuesta=dur, texto=bonito(motor.f_txt))
        self.grafica.fijar(motor.fn, motor.d1n, f"f(x) = {bonito(motor.f_txt)}", est)
        self.grafica.encuadrar()
        if self.tutor.pendiente_tras_estudio:
            k = self.tutor.pendiente_tras_estudio
            self.tutor.pendiente_tras_estudio = None
            for m in self.tutor.preguntar(k):
                self._mostrar(m)
        elif not self._silencioso:
            self.chat_sistema("Listo. Pregúntame por cualquier propiedad, pulsa una del panel o escribe "
                              "«estudio completo». " + ("En modo tutor te pediré que lo intentes primero."
                                                       if self.tutor.modo_tutor else ""))

    # ---------------------------------------------------------------- panel de propiedades
    def _pintar_propiedades(self):
        t = self.panel
        pos = t.yview()[0]
        t.configure(state="normal")
        t.delete("1.0", "end")
        for k in MotorFunciones.ORDEN:
            p = self._est_parcial.props.get(k)
            if p is None:
                t.insert("end", f"⏳ {_nombre_corto(k)}…\n", ("espera",))
                continue
            enlace = f"prop_{k}"
            extra = ("activa",) if k == self.prop_activa else ()
            t.insert("end", ("✔ " if p.exacto else "≈ ") + p.titulo + "\n",
                     ("exacto" if p.exacto else "aprox", enlace) + extra)
            t.insert("end", p.resultado + "\n", ("res", enlace) + extra)
            t.tag_bind(enlace, "<Button-1>", lambda e, k=k: self._clic_propiedad(k))
            t.tag_bind(enlace, "<Enter>", lambda e: t.configure(cursor="hand2"))
            t.tag_bind(enlace, "<Leave>", lambda e: t.configure(cursor="arrow"))
        t.insert("end", "\n✔ exacto (SymPy) · ≈ con apoyo numérico · Pulsa una propiedad para ver la justificación "
                        "y resaltarla en la gráfica.", ("nota",))
        t.configure(state="disabled")
        t.yview_moveto(pos)

    def _clic_propiedad(self, k: str):
        self.prop_activa = k
        self._pintar_propiedades()
        self.grafica.resaltar(k)
        p = self._est_parcial.props.get(k)
        if p is None:
            return
        self.chat_estudiante(f"Explícame {NOMBRES.get(k, k)}")
        self.chat_sistema(self.tutor._tarjeta(p))

    # ---------------------------------------------------------------- informe
    def exportar(self):
        if self.tutor.estudio is None:
            messagebox.showinfo("Informe", "Espera a que termine el estudio de la función.", parent=self)
            return
        ruta = filedialog.asksaveasfilename(parent=self, title="Guardar informe", defaultextension=".html",
                                            initialfile="informe_funciai.html", filetypes=[("HTML", "*.html")])
        if not ruta:
            return
        png = os.path.splitext(ruta)[0] + "_grafica.png"
        self.grafica.fig.savefig(png, dpi=160)
        est = self.tutor.estudio
        filas = "".join(
            f"<h3>{html.escape(p.titulo)} {'(exacto)' if p.exacto else '(con apoyo numérico)'}</h3>"
            f"<p><b>{html.escape(p.resultado)}</b></p><ol>"
            + "".join(f"<li>{html.escape(s)}</li>" for s in p.pasos) + "</ol>" for p in est.props.values())
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(f"<html><head><meta charset='utf-8'><title>FunciAI</title></head>"
                     f"<body style='font-family:Segoe UI,Arial;max-width:900px;margin:auto'>"
                     f"<h1>Estudio de f(x) = {html.escape(bonito(est.expr))}</h1>"
                     f"<img src='{os.path.basename(png)}' style='max-width:100%'>{filas}"
                     f"<p style='color:#777'>Generado por FunciAI. Resultados verificados con SymPy.</p></body></html>")
        self.chat_sistema(f"Informe guardado en <b>{html.escape(ruta)}</b>.", "sistema")

    def _participante(self):
        """Código anónimo del estudiante (p. ej. «E07») para cruzar la bitácora con pretest/postest."""
        if self.tutor.bitacora is None:
            return
        cod = simpledialog.askstring("Participante", "Código anónimo del participante (sin nombres):", parent=self)
        if cod is not None:
            self.tutor.bitacora.participante = re.sub(r"[^\w-]", "", cod.strip())[:20]
            self.chat_sistema(f"Sesión registrada con el código <b>{html.escape(self.tutor.bitacora.participante)}</b>.",
                              "sistema")

    def _cerrar(self):
        self.grafica._parar_anim()
        self.quit()
        self.destroy()


def main():
    if sys.platform.startswith("win"):            # letras nítidas con escalado de Windows (125 %, 150 %)
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
    app = FunciAI()
    app.mainloop()


if __name__ == "__main__":
    main()
