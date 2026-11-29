"""
FunciAI — Capa pedagógica: interpreta lo que escribe el estudiante, decide el nivel de
ayuda con el modelo BKT, comprueba sus respuestas contra el motor simbólico y redacta
la explicación. No depende de la interfaz gráfica: se puede usar desde consola.

Toda afirmación matemática procede del motor (funciai_motor). El modelo de lenguaje,
si se configura, solo reescribe la explicación; nunca decide un resultado.
"""
from __future__ import annotations

import html
import json
import os
import csv
import random
import re
import time
import uuid
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import sympy as sp

from funciai_motor import (BANCO_EJERCICIOS, EJEMPLOS_ANALOGOS, NIVELES, RECORDATORIOS, X,
                           EstadoBKT, Estudio, MotorFunciones, Propiedad, bonito, leer_funcion,
                           limpiar_texto, nivel_ayuda)

# --------------------------------------------------------------------------------
# Intenciones
# --------------------------------------------------------------------------------
INTENCIONES: List[Tuple[str, str]] = [
    ("estudio", r"estudio completo|analiza|análisis|todas? (las )?propiedades|estudia|resumen|todo"),
    ("dominio", r"dominio"),
    ("imagen", r"imagen|rango|recorrido|codominio"),
    ("interceptos", r"intercep|corte|corta (a|al|con) (los )?ej|eje y|eje x"),
    ("ceros", r"cero|ra[ií]z|ra[ií]ces|f\(x\) ?= ?0|se anula"),
    ("signo", r"signo|positiv|negativ"),
    ("paridad", r"paridad|simetr|\bpar\b|\bimpar\b|periód|period"),
    ("monotonia", r"monoton|crec|decrec|aument|disminu"),
    ("extremos", r"extrem|m[aá]xim|m[ií]nim|crític"),
    ("concavidad", r"concav|convex|inflex"),
    ("asintotas", r"as[ií]ntot|discontinu|hueco"),
    ("inversa", r"invers|inyectiv|biyectiv|f\^-1|f⁻¹"),
    ("derivada", r"deriv"),
    ("integral", r"integral|primitiva|antiderivada"),
    ("limite", r"l[ií]mite|tiende"),
    ("grafica", r"gr[aá]fic|dibuj|plot|traza"),
    ("ejercicio", r"ejercicio|pr[aá]ctica|ponme|ev[aá]lua(me)?|pregúntame|quiz"),
    ("pista", r"pista|ayuda|no s[eé]|no entiendo|otra pista"),
    ("solucion", r"soluci[oó]n|resp(uesta|óndeme)|dime la respuesta|mu[eé]strame"),
    ("ayuda_general", r"qu[eé] puedes hacer|c[oó]mo (te )?uso|instrucciones|hola|buenas"),
]

NOMBRES = {"dominio": "el dominio", "imagen": "la imagen", "ceros": "los ceros", "interceptos": "los interceptos",
           "signo": "el signo", "paridad": "la simetría (paridad)", "monotonia": "la monotonía",
           "extremos": "los extremos relativos", "concavidad": "la concavidad", "asintotas": "las asíntotas",
           "inversa": "la inversa", "derivada": "la derivada", "integral": "una primitiva", "limite": "el límite"}

PREGUNTA_TUTOR = {
    "dominio": "¿Qué valores de x puede tomar f? Escríbelo, por ejemplo, como «x ≠ 2», «x ≥ −1» o con intervalos «[−1, 2) U (2, oo)».",
    "imagen": "¿Qué valores de y alcanza f? Escríbelo con intervalos, por ejemplo «[0, oo)».",
    "ceros": "¿Para qué valores de x se cumple f(x) = 0? Escríbelos separados por comas.",
    "interceptos": "¿En qué punto corta f al eje Y? Escribe el valor de f(0) (o «no corta»).",
    "signo": "¿En qué intervalos es f positiva? Escríbelos con intervalos, por ejemplo «(−oo, −2) U (2, oo)».",
    "paridad": "¿f es par, impar o ninguna de las dos?",
    "monotonia": "¿En qué intervalos crece f? Escríbelos con intervalos.",
    "extremos": "¿En qué valores de x hay extremos relativos? Escríbelos separados por comas (o «ninguno»).",
    "concavidad": "¿En qué intervalos es f cóncava hacia arriba?",
    "asintotas": "¿Tiene asíntotas verticales? Escribe sus valores de x separados por comas (o «ninguna»).",
    "inversa": "¿Es f inyectiva, es decir, tiene inversa en todo su dominio? Responde «sí» o «no».",
}


def sin_tildes(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def detectar_intencion(texto: str) -> List[str]:
    t = sin_tildes(texto.lower())
    return [k for k, rx in INTENCIONES if re.search(rx, t)]


CONECTORES = {"y", "en", "con", "para", "cuando", "su", "sus", "el", "la", "los", "las", "de", "del", "dime",
              "que", "qué", "cual", "cuál", "cuales", "cuáles", "calcula", "halla", "estudia", "donde", "dónde",
              "es", "tiene", "por", "favor", "luego", "despues", "después", "al", "a"}


def extraer_funcion(texto: str) -> Optional[str]:
    """Extrae la función de frases como «f(x) = (x+1)/(x-2) y su dominio».

    Se corta en el primer conector del español y, de los prefijos restantes, se toma el más largo
    que SymPy puede leer como función de x (evita que «y su dominio» se lea como parte de f).
    """
    m = re.search(r"(?:f\s*\(\s*x\s*\)|\by)\s*=\s*([^\n;?¿]+)", texto)
    if not m:
        return None
    fichas = m.group(1).strip().rstrip(".,").split()
    corte = next((i for i, w in enumerate(fichas) if i > 0 and w.lower().strip(",.") in CONECTORES), len(fichas))
    fichas = fichas[:corte]
    for n in range(len(fichas), 0, -1):
        cand = " ".join(fichas[:n]).rstrip(".,")
        try:
            leer_funcion(cand)
            return cand
        except Exception:  # noqa: BLE001
            continue
    return " ".join(fichas).rstrip(".,") or None


# --------------------------------------------------------------------------------
# Lectura y comparación de respuestas del estudiante
# --------------------------------------------------------------------------------
def leer_conjunto(txt: str) -> sp.Set:
    """Lee un subconjunto de ℝ escrito como intervalos, desigualdades o 'R \\ {a}'."""
    t = limpiar_texto(txt).lower().replace(" ", "").replace("+∞", "oo").replace("∞", "oo").replace("inf", "oo")
    t = t.replace("∪", "u").replace("|", "u").replace("ℝ", "r").replace("reales", "r")
    if t in ("r", "(-oo,oo)", "(-oo,+oo)") or t.startswith("todoslos"):
        return sp.S.Reals
    if t in ("vacio", "vacío", "∅", "ninguno", "{}"):
        return sp.S.EmptySet
    m = re.fullmatch(r"r[-\\]\{([^}]*)\}", t)
    if m:
        return sp.Complement(sp.S.Reals, sp.FiniteSet(*[sp.sympify(v) for v in m.group(1).split(",") if v]))
    m = re.fullmatch(r"x(!=|≠|<>)(.+)", t)
    if m:
        vals = [sp.sympify(limpiar_texto(v)) for v in re.split(r",|y", m.group(2)) if v]
        return sp.Complement(sp.S.Reals, sp.FiniteSet(*vals))
    m = re.fullmatch(r"x(>=|≥|>|<=|≤|<)(.+)", t)
    if m:
        op, v = m.group(1), sp.sympify(limpiar_texto(m.group(2)))
        return {">=": sp.Interval(v, sp.oo), "≥": sp.Interval(v, sp.oo), ">": sp.Interval.open(v, sp.oo),
                "<=": sp.Interval(-sp.oo, v), "≤": sp.Interval(-sp.oo, v), "<": sp.Interval.open(-sp.oo, v)}[op]
    m = re.fullmatch(r"(.+)(<=|≤|<)x(<=|≤|<)(.+)", t)
    if m:
        a, b = sp.sympify(limpiar_texto(m.group(1))), sp.sympify(limpiar_texto(m.group(4)))
        return sp.Interval(a, b, m.group(2) == "<", m.group(3) == "<")
    piezas = []
    for trozo in _trozos_union(t):
        if trozo.startswith("{") and trozo.endswith("}"):
            piezas.append(sp.FiniteSet(*[_num_conj(v) for v in _partir_nivel0(trozo[1:-1], ",") if v]))
            continue
        if len(trozo) < 5 or trozo[0] not in "[(" or trozo[-1] not in "])":
            raise ValueError("no entiendo ese conjunto")
        extremos = _partir_nivel0(trozo[1:-1], ",")
        if len(extremos) != 2:
            raise ValueError("no entiendo ese conjunto")
        a, b = extremos
        av = -sp.oo if a == "-oo" else _num_conj(a)
        bv = sp.oo if b in ("oo", "+oo") else _num_conj(b)
        piezas.append(sp.Interval(av, bv, trozo[0] == "(", trozo[-1] == ")"))
    if not piezas:
        raise ValueError("no entiendo ese conjunto")
    return sp.Union(*piezas)


def _num_conj(v: str) -> sp.Expr:
    return _num(v)


def _partir_nivel0(t: str, sep: str) -> List[str]:
    """Parte t por sep solo fuera de paréntesis: «-1,sqrt(2)» → ['-1', 'sqrt(2)']."""
    out, prof, ini = [], 0, 0
    for i, c in enumerate(t):
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
        elif c == sep and prof == 0:
            out.append(t[ini:i])
            ini = i + 1
    out.append(t[ini:])
    return out


def _trozos_union(t: str) -> List[str]:
    """Separa «[a,b)u(c,d]» en intervalos, respetando funciones como sqrt( ) dentro de los extremos."""
    out, prof, ini, i = [], 0, 0, 0
    while i < len(t):
        c = t[i]
        if c in "[(" and (i == ini):
            prof = 1
        elif c == "(":
            prof += 1
        elif c in ")]":
            prof -= 1
            if prof == 0:
                out.append(t[ini:i + 1])
                j = i + 1
                if j < len(t) and t[j] == "u":
                    j += 1
                ini = j
                i = j
                continue
        elif c == "{" and i == ini:
            k = t.index("}", i)
            out.append(t[i:k + 1])
            ini = k + 2 if k + 1 < len(t) and t[k + 1] == "u" else k + 1
            i = ini
            continue
        i += 1
    if ini < len(t):
        out.append(t[ini:])
    return out


def _bordes(S: sp.Set) -> List[float]:
    out = []
    for I in ([S] if isinstance(S, sp.Interval) else list(getattr(S, "args", []))):
        if isinstance(I, sp.Interval):
            for e in (I.start, I.end):
                if e not in (sp.oo, -sp.oo):
                    out.append(float(sp.N(e)))
        elif isinstance(I, sp.FiniteSet):
            out += [float(sp.N(e)) for e in I]
        elif isinstance(I, sp.Set):
            out += _bordes(I)
    return out


def conjuntos_iguales(A: sp.Set, B: sp.Set, tol: float = 2e-3, bordes_cuentan: bool = True) -> bool:
    """Igualdad de subconjuntos de ℝ con tolerancia en los bordes (el estudiante redondea)."""
    ba, bb = sorted(_bordes(A)), sorted(_bordes(B))
    if len(ba) != len(bb) or any(abs(x - y) > tol * max(1.0, abs(y)) for x, y in zip(ba, bb)):
        return False
    bordes = ba + bb
    pts = [t for t in np.linspace(-25, 25, 2001) if all(abs(t - b) > tol * max(1.0, abs(b)) for b in bordes)]
    for t in pts:
        a = A.contains(sp.Float(t, 15))
        b = B.contains(sp.Float(t, 15))
        if a in (sp.true, sp.false) and b in (sp.true, sp.false) and a != b:
            return False
    for x, y in zip(ba, bb) if bordes_cuentan else []:  # ¿el borde está incluido en ambos o en ninguno?
        if abs(x - y) < 1e-9:
            a, b = A.contains(sp.Float(x, 15)), B.contains(sp.Float(y, 15))
            if a in (sp.true, sp.false) and b in (sp.true, sp.false) and a != b:
                return False
    return True


def leer_numeros(txt: str) -> List[float]:
    t = limpiar_texto(txt).lower()
    if re.search(r"ningun|no tiene|no hay|vac", t):
        return []
    vals = []
    for v in re.split(r"[;,]|\by\b", t):
        v = v.strip().replace("x=", "")
        if v:
            vals.append(float(sp.N(_num(v))))
    return sorted(vals)


def _num(v: str) -> sp.Expr:
    from sympy.parsing.sympy_parser import parse_expr
    from funciai_motor import LOCAL, TRANS
    return parse_expr(limpiar_texto(v), local_dict=LOCAL, transformations=TRANS)


def listas_iguales(a: List[float], b: List[float], tol: float = 1e-3) -> bool:
    return len(a) == len(b) and all(abs(x - y) <= tol * max(1, abs(y)) for x, y in zip(sorted(a), sorted(b)))


# --------------------------------------------------------------------------------
# Modelo de lenguaje opcional (solo redacta)
# --------------------------------------------------------------------------------
SISTEMA_LLM = (
    "Eres FunciAI, tutor de funciones reales de variable real para estudiantes de primer año. "
    "Reglas: (1) usa ÚNICAMENTE los resultados y pasos verificados que se te entregan; no calcules ni "
    "añadas resultados nuevos; (2) escribe en español claro, con notación matemática sencilla en texto; "
    "(3) respeta el nivel de ayuda indicado; (4) termina con una pregunta breve que haga avanzar al estudiante.")


def llm_disponible() -> Optional[str]:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    return None


def llm_redactar(usuario: str, timeout: float = 30.0) -> Optional[str]:
    """Llama al proveedor configurado por variables de entorno; devuelve None si no hay o falla."""
    prov = llm_disponible()
    try:
        if prov == "anthropic":
            modelo = os.environ.get("FUNCIAI_MODELO", "claude-sonnet-5-5")
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=json.dumps({"model": modelo, "max_tokens": 700, "system": SISTEMA_LLM,
                                 "messages": [{"role": "user", "content": usuario}]}).encode(),
                headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                         "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return "".join(b.get("text", "") for b in json.loads(r.read())["content"])
        if prov == "openai":
            modelo = os.environ.get("FUNCIAI_MODELO", "gpt-4o-mini")
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=json.dumps({"model": modelo, "temperature": 0.3,
                                 "messages": [{"role": "system", "content": SISTEMA_LLM},
                                              {"role": "user", "content": usuario}]}).encode(),
                headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())["choices"][0]["message"]["content"]
    except Exception:  # noqa: BLE001
        return None
    return None


# --------------------------------------------------------------------------------
# Bitácora anónima de interacciones (datos para estudios de aula)
# --------------------------------------------------------------------------------
class Bitacora:
    """Registra cada evento de la sesión en un CSV, sin datos personales.

    La sesión se identifica con un código aleatorio; el docente puede añadir un código de
    participante (p. ej. «E07») para cruzar los registros con un pretest/postest.
    """
    CAMPOS = ["sesion", "participante", "marca_tiempo", "segundos_desde_inicio", "evento", "funcion",
              "propiedad", "nivel_ayuda", "correcto", "p_dominio_antes", "p_dominio_despues",
              "segundos_respuesta", "modo", "texto"]

    def __init__(self, ruta: str, participante: str = ""):
        self.ruta = ruta
        self.sesion = uuid.uuid4().hex[:10]
        self.participante = participante
        self.t0 = time.time()
        nuevo = not os.path.exists(ruta) or os.path.getsize(ruta) == 0
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        if nuevo:
            with open(ruta, "w", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerow(self.CAMPOS)

    def registrar(self, evento: str, **kw):
        fila = {"sesion": self.sesion, "participante": self.participante,
                "marca_tiempo": time.strftime("%Y-%m-%d %H:%M:%S"),
                "segundos_desde_inicio": f"{time.time() - self.t0:.1f}", "evento": evento}
        for k, v in kw.items():
            fila[k] = f"{v:.4f}" if isinstance(v, float) else ("" if v is None else str(v))
        try:
            with open(self.ruta, "a", newline="", encoding="utf-8") as fh:
                csv.DictWriter(fh, fieldnames=self.CAMPOS, extrasaction="ignore").writerow(fila)
        except OSError:
            pass


# --------------------------------------------------------------------------------
# Tutor
# --------------------------------------------------------------------------------
@dataclass
class Mensaje:
    html: str
    resaltar: Optional[str] = None       # propiedad que la gráfica debe destacar
    nueva_funcion: Optional[str] = None  # texto de función que la interfaz debe estudiar
    tipo: str = "tutor"


@dataclass
class Tutor:
    modo_tutor: bool = True                         # True: pistas graduadas; False: solución directa
    estados: Dict[str, EstadoBKT] = field(default_factory=dict)
    estudio: Optional[Estudio] = None
    motor: Optional[MotorFunciones] = None
    pendiente: Optional[str] = None                 # propiedad sobre la que el tutor hizo una pregunta
    nivel_extra: Dict[str, int] = field(default_factory=dict)
    mostrados: Dict[str, set] = field(default_factory=dict)
    historial: List[Tuple[str, str]] = field(default_factory=list)
    usar_llm: bool = False
    pendiente_tras_estudio: Optional[str] = None
    bitacora: Optional[Bitacora] = None
    t_pregunta: Dict[str, float] = field(default_factory=dict)

    def _log(self, evento: str, **kw):
        if self.bitacora is not None:
            f = bonito(self.estudio.expr) if self.estudio is not None else ""
            self.bitacora.registrar(evento, funcion=f, modo="tutor" if self.modo_tutor else "solucion", **kw)

    def estado(self, c: str) -> EstadoBKT:
        return self.estados.setdefault(c, EstadoBKT())

    # ------------------------------------------------------------------
    def responder(self, texto: str) -> List[Mensaje]:
        self.historial.append(("estudiante", texto))
        self._log("mensaje", texto=texto[:200])
        nueva = extraer_funcion(texto)
        intents = detectar_intencion(texto)
        if nueva:
            propias = [k for k in intents if k in PREGUNTA_TUTOR]
            self.pendiente_tras_estudio = propias[0] if propias else None
            return [Mensaje(f"Entendido: vamos a estudiar <b>f(x) = {html.escape(nueva)}</b>. Calculo sus propiedades…",
                            nueva_funcion=nueva, tipo="sistema")]
        if self.pendiente and (not intents or (intents[0] == self.pendiente and not re.search(r"\?|¿", texto))
                               or (self.pendiente == "paridad" and intents[0] == "paridad")):
            return self.corregir(self.pendiente, texto)
        if self.pendiente and intents and intents[0] in ("pista", "solucion"):
            return self.pista(self.pendiente) if intents[0] == "pista" else self.solucion(self.pendiente)
        if not intents:
            if self.pendiente:
                return self.corregir(self.pendiente, texto)
            return [Mensaje("No identifiqué la pregunta. Puedes escribir, por ejemplo: «f(x) = (x+1)/(x-2)», "
                            "«¿cuál es el dominio?», «¿dónde crece?», «estudio completo» o «ponme un ejercicio».")]
        k = intents[0]
        if k == "ayuda_general":
            return [Mensaje(AYUDA_HTML)]
        if self.estudio is None and k not in ("ejercicio",):
            return [Mensaje("Primero escribe una función, por ejemplo <b>f(x) = x^3 - 3x</b>.")]
        if k == "estudio":
            return [self.resumen()]
        if k == "grafica":
            return [Mensaje("La gráfica está a la derecha. Activa las capas para ver ceros, extremos, asíntotas, "
                            "monotonía o la inversa; pasa el ratón para ver la tangente.", resaltar="grafica")]
        if k == "ejercicio":
            return self.ejercicio()
        if k in ("pista", "solucion"):
            return [Mensaje("¿Sobre qué propiedad? Pregunta, por ejemplo, «¿cuál es el dominio?».")]
        if k == "limite":
            t = texto.lower().replace("menos infinito", "-oo").replace("más infinito", "oo").replace("infinito", "oo")
            m = re.search(r"(?:tiende\s+a|→|->)\s*([^\s?¿,;]+)", t)
            punto = (m.group(1) if m else "oo").replace("+oo", "oo")
            p = self.motor.limite(punto)
            return [Mensaje(self._tarjeta(p, completo=True))]
        if k in ("derivada", "integral"):
            p = getattr(self.motor, k)()
            return [Mensaje(self._tarjeta(p, completo=True))]
        return self.preguntar(k)

    # ------------------------------------------------------------------
    def preguntar(self, k: str) -> List[Mensaje]:
        p = self.estudio.props.get(k) if self.estudio else None
        if p is None:
            return [Mensaje("Todavía estoy calculando esa propiedad; vuelve a preguntar en un momento.")]
        if not self.modo_tutor or k not in PREGUNTA_TUTOR:
            self.pendiente = None
            return [Mensaje(self._tarjeta(p, completo=True), resaltar=k)]
        st = self.estado(k)
        nivel = nivel_ayuda(st.p_Kn)
        if nivel == "H4":          # el primer intento siempre es del estudiante: se abre con un ejemplo análogo
            nivel = "H3"
        self.pendiente = k
        self.nivel_extra[k] = 0
        self.mostrados[k] = {nivel}
        self.t_pregunta[k] = time.time()
        self._log("pregunta", propiedad=k, nivel_ayuda=nivel, p_dominio_antes=st.p_Kn)
        cuerpo = [f"<b>Vamos con {NOMBRES[k]}.</b> Nivel de ayuda: {nivel} — {NIVELES[nivel]} "
                  f"(nivel estimado: {st.p_Kn:.0%})."]
        cuerpo.append(self._ayuda_nivel(k, nivel, p))
        if nivel != "H4":
            cuerpo.append(f"<i>{PREGUNTA_TUTOR[k]}</i> Si te atascas, escribe «pista»; para ver todo, «solución».")
        else:
            self.pendiente = None
        return [Mensaje("<br>".join(cuerpo), resaltar=k if nivel == "H4" else None)]

    def _ayuda_nivel(self, k: str, nivel: str, p: Propiedad) -> str:
        if nivel == "H1":
            return "💡 " + RECORDATORIOS.get(k, "")
        if nivel == "H2":
            pasos = [s for s in p.pasos if not s.startswith("•")][:1]
            sub = {"dominio": ["Busca denominadores", "Busca raíces de índice par", "Busca logaritmos",
                               "Une las condiciones"],
                   "monotonia": ["Deriva f", "Resuelve f'(x) = 0 y busca dónde f' no existe",
                                 "Prueba el signo de f' en cada intervalo"],
                   "extremos": ["Halla los puntos críticos", "Mira cómo cambia el signo de f' en cada uno"],
                   "signo": ["Halla los ceros", "Marca también los puntos fuera del dominio",
                             "Prueba un valor en cada intervalo"],
                   "inversa": ["¿Es f estrictamente monótona?", "Despeja x en y = f(x)", "Intercambia x e y"],
                   }.get(k, ["Recuerda la definición", "Aplícala a esta f", "Comprueba el resultado"])
            return "🧩 Divide el problema: " + " → ".join(f"<b>{i + 1}.</b> {s}" for i, s in enumerate(sub)) + \
                   ("<br>" + html.escape(pasos[0]) if pasos else "")
        if nivel == "H3":
            return "📘 " + html.escape(EJEMPLOS_ANALOGOS.get(k, RECORDATORIOS.get(k, "")))
        return self._tarjeta(p, completo=True)

    def pista(self, k: str) -> List[Mensaje]:
        p = self.estudio.props[k]
        vistos = self.mostrados.setdefault(k, set())
        # Andamiaje creciente: la ayuda nunca retrocede a un nivel menor que el ya mostrado.
        orden = ("H1", "H2", "H3", "H4")
        tope = max((orden.index(h) for h in vistos if h in orden), default=-1)
        nivel = orden[min(tope + 1, 3)]
        vistos.add(nivel)
        self._log("pista", propiedad=k, nivel_ayuda=nivel, p_dominio_antes=self.estado(k).p_Kn)
        if nivel == "H4":
            return self.solucion(k)
        return [Mensaje(f"Pista ({nivel} — {NIVELES[nivel]}):<br>" + self._ayuda_nivel(k, nivel, p) +
                        f"<br><i>{PREGUNTA_TUTOR.get(k, '')}</i>")]

    def solucion(self, k: str) -> List[Mensaje]:
        self.pendiente = None
        antes = self.estado(k).p_Kn
        self.estado(k).actualizar(False)
        self._log("solucion", propiedad=k, nivel_ayuda="H4", p_dominio_antes=antes,
                  p_dominio_despues=self.estado(k).p_Kn)
        return [Mensaje(self._tarjeta(self.estudio.props[k], completo=True), resaltar=k)]

    # ------------------------------------------------------------------
    def corregir(self, k: str, respuesta: str) -> List[Mensaje]:
        p = self.estudio.props[k]
        try:
            ok = self._es_correcta(k, respuesta, p)
        except Exception:  # noqa: BLE001
            return [Mensaje("No pude leer tu respuesta. Escríbela, por ejemplo, como "
                            "«(−oo, 2) U (2, oo)», «x ≠ 2», «−1, 3» o «par».")]
        if ok is None:
            self.pendiente = None
            return [Mensaje("Para esta propiedad no puedo corregir automáticamente; te muestro la solución para que "
                            "la compares con la tuya.<br>" + self._tarjeta(p, completo=True), resaltar=k)]
        st = self.estado(k)
        antes = st.p_Kn
        st.actualizar(ok)
        t_q = self.t_pregunta.get(k)
        self._log("respuesta", propiedad=k, correcto=int(ok), p_dominio_antes=antes, p_dominio_despues=st.p_Kn,
                  segundos_respuesta=(time.time() - t_q) if t_q else None, texto=respuesta[:200])
        if ok:
            self.pendiente = None
            return [Mensaje(f"✅ <b>¡Correcto!</b> Tu nivel estimado en {NOMBRES[k]} sube de {antes:.0%} a {st.p_Kn:.0%}."
                            f"<br>Resultado: {html.escape(p.resultado)}", resaltar=k, tipo="ok")]
        self.nivel_extra[k] = self.nivel_extra.get(k, 0)
        return [Mensaje(f"❌ Todavía no. Revisa tu razonamiento (nivel estimado: {antes:.0%} → {st.p_Kn:.0%}).<br>"
                        + self.pista(k)[0].html, tipo="error")]

    def _es_correcta(self, k: str, r: str, p: Propiedad) -> Optional[bool]:
        r0 = r.strip().lower()
        if k in ("dominio", "imagen"):
            return conjuntos_iguales(leer_conjunto(r), p.datos["conjunto"])
        if k == "ceros":
            return listas_iguales(leer_numeros(r), p.datos.get("ceros", []))
        if k == "interceptos":
            y0 = p.datos.get("y0")
            if y0 is None:
                return bool(re.search(r"no", r0))
            return listas_iguales(leer_numeros(r.replace("(0,", "").replace(")", "")), [y0])
        if k == "paridad":
            tipo = p.datos.get("tipo")
            r1 = sin_tildes(r0)
            if re.search(r"\bni\b|ningun|no es (par|impar)|tampoco", r1):
                dice = "ninguna"
            else:
                dice = "impar" if "impar" in r1 else "par" if re.search(r"\bpar\b", r1) else "ninguna"
            return dice == tipo
        if k == "extremos":
            xs = [c for c, _ in p.datos.get("max", [])] + [c for c, _ in p.datos.get("min", [])]
            return listas_iguales(leer_numeros(r), xs)
        if k == "asintotas":
            return listas_iguales(leer_numeros(r), p.datos.get("verticales", []))
        if k == "inversa":
            si = bool(re.search(r"\bs[ií]\b|tiene|inyectiva", r0)) and not re.search(r"\bno\b", r0)
            return si == (p.datos.get("global") is not None)
        if k in ("signo", "monotonia", "concavidad"):
            tramos = p.datos.get("tramos") or self._tramos_concavidad()
            if not tramos:
                return None
            pos = [sp.Interval.open(sp.Float(u) if np.isfinite(u) else -sp.oo, sp.Float(v) if np.isfinite(v) else sp.oo)
                   for u, v, s in tramos if s > 0]
            return conjuntos_iguales(leer_conjunto(r), sp.Union(*pos) if pos else sp.S.EmptySet, bordes_cuentan=False)
        return None

    def _tramos_concavidad(self):
        if self.motor is None:
            return None
        pts = [sp.Float(c) for c, _ in self.estudio.props["concavidad"].datos.get("inflexion", [])]
        return [(float(sp.N(u)) if u != -sp.oo else -np.inf, float(sp.N(v)) if v != sp.oo else np.inf, s)
                for u, v, s, _ in self.motor._intervalos_signo(self.motor.d2n, pts)]

    # ------------------------------------------------------------------
    def _tarjeta(self, p: Propiedad, completo: bool = True) -> str:
        marca = "✔ exacto" if p.exacto else "≈ con apoyo numérico"
        h = [f"<b>{html.escape(p.titulo)}</b> <span style='color:#7a7a7a'>({marca})</span>",
             f"<div style='margin:4px 0 6px 0; padding:6px 8px; background:#eef4ff; border-left:4px solid #2b6cb0'>"
             f"{html.escape(p.resultado)}</div>"]
        if completo and p.pasos:
            h.append("<ol style='margin-top:2px'>" + "".join(f"<li>{html.escape(s.lstrip('• '))}</li>" for s in p.pasos) + "</ol>")
        if self.usar_llm and llm_disponible():
            txt = llm_redactar(f"Función: f(x) = {bonito(self.estudio.expr)}\nPropiedad: {p.titulo}\n"
                               f"Resultado verificado: {p.resultado}\nPasos verificados: {' | '.join(p.pasos)}\n"
                               "Explícalo en 4 a 6 frases para un estudiante de primer año.")
            if txt:
                h.append("<div style='color:#2f4f4f'><i>Explicación del asistente:</i> " + html.escape(txt) + "</div>")
        return "".join(h)

    def resumen(self) -> Mensaje:
        filas = "".join(f"<tr><td style='padding:2px 8px'><b>{html.escape(p.titulo)}</b></td>"
                        f"<td style='padding:2px 8px'>{html.escape(p.resultado)}{'' if p.exacto else ' ≈'}</td></tr>"
                        for p in self.estudio.props.values())
        return Mensaje(f"<b>Estudio completo de f(x) = {html.escape(bonito(self.estudio.expr))}</b>"
                       f"<table style='margin-top:4px'>{filas}</table>"
                       "<i>Pulsa cualquier propiedad del panel para ver su justificación y destacarla en la gráfica.</i>",
                       resaltar="estudio")

    def ejercicio(self) -> List[Mensaje]:
        f = random.choice(BANCO_EJERCICIOS)
        candidatas = ["dominio", "ceros", "paridad", "extremos", "asintotas", "interceptos", "inversa", "imagen"]
        debil = min(candidatas, key=lambda c: self.estado(c).p_Kn + random.random() * 0.05)
        self.pendiente_tras_estudio = debil
        return [Mensaje(f"📝 <b>Ejercicio</b>: estudia <b>f(x) = {html.escape(f)}</b>. Te preguntaré por "
                        f"{NOMBRES[debil]}, que es el concepto en el que el modelo te estima menos dominio.",
                        nueva_funcion=f, tipo="sistema")]


AYUDA_HTML = (
    "<b>Hola, soy FunciAI.</b> Estudio contigo funciones reales de variable real.<br>"
    "• Escribe una función: <code>f(x) = (x^2-1)/(x-1)</code>, <code>sqrt(4-x^2)</code>, <code>x e^(-x)</code>, "
    "<code>ln(x^2-1)</code>, <code>|x-1|</code>, <code>sin(2x)</code>, o con parámetros: <code>a x^2 + b</code>.<br>"
    "• Pregunta: «¿dominio?», «¿imagen?», «¿ceros?», «¿dónde crece?», «¿es par?», «¿extremos?», "
    "«¿asíntotas?», «¿tiene inversa?», «derivada», «límite cuando x tiende a 2», «estudio completo».<br>"
    "• En <b>modo tutor</b> te pregunto primero y te doy pistas graduadas (H1 a H4) según lo que sabes; "
    "en <b>modo solución</b> respondo directamente con los pasos.<br>"
    "• «Ponme un ejercicio» elige una función y el concepto que menos dominas.")
