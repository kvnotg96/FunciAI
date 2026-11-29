"""
FunciAI — Motor simbólico-numérico para el estudio de funciones reales de variable real.

Calcula, con SymPy y verificación numérica, todas las propiedades que se estudian en un
curso de Cálculo I: dominio, imagen, ceros, interceptos, signo, monotonía, extremos,
concavidad, simetría (paridad), periodicidad, asíntotas e inversa. Cada propiedad se
devuelve con su resultado y con los pasos que lo justifican, para que el tutor
(la interfaz o un modelo de lenguaje) explique sin inventar nada.

Licencia: MIT.
"""
from __future__ import annotations

__version__ = "1.1.2"

import math
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import sympy as sp
from sympy.calculus.util import continuous_domain, function_range
from sympy.parsing.sympy_parser import (convert_xor, implicit_multiplication_application,
                                        parse_expr, standard_transformations)

X = sp.Symbol("x", real=True)
Y = sp.Symbol("y", real=True)
PARAM_NAMES = ["a", "b", "c", "k", "m", "n", "p", "q", "h"]
PARAMS = {nm: sp.Symbol(nm, real=True) for nm in PARAM_NAMES}
TRANS = standard_transformations + (implicit_multiplication_application, convert_xor)
LOCAL = {"x": X, "e": sp.E, "pi": sp.pi, "π": sp.pi, "ln": sp.log, "log": sp.log,
         "sen": sp.sin, "tg": sp.tan, "tan": sp.tan, "abs": sp.Abs, "raiz": sp.sqrt,
         "sqrt": sp.sqrt, "exp": sp.exp, "arcsen": sp.asin, "arcsin": sp.asin,
         "arccos": sp.acos, "arctan": sp.atan, "arctg": sp.atan, "cbrt": sp.cbrt,
         "sec": sp.sec, "csc": sp.csc, "cot": sp.cot, "senh": sp.sinh, "cosh": sp.cosh,
         **PARAMS}


# ----------------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------------
class Tiempo(Exception):
    pass


def con_limite(fn: Callable, *args, segundos: float = 4.0, **kw):
    """Ejecuta fn con un límite de tiempo; si se agota, lanza Tiempo.

    SymPy puede tardar mucho en algunos casos (imagen, simplificación). El hilo que se
    agota queda en segundo plano y el motor sigue con su respaldo numérico.
    """
    res: Dict[str, Any] = {}

    def run():
        try:
            res["v"] = fn(*args, **kw)
        except Exception as e:  # noqa: BLE001
            res["e"] = e

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(segundos)
    if t.is_alive():
        raise Tiempo(f"{getattr(fn, '__name__', 'cálculo')} superó {segundos:.0f} s")
    if "e" in res:
        raise res["e"]
    return res["v"]


def limpiar_texto(s: str) -> str:
    s = s.strip().replace("−", "-").replace("·", "*").replace("×", "*").replace("÷", "/")
    s = s.replace("²", "^2").replace("³", "^3").replace("√", "sqrt")
    s = re.sub(r"\|([^|]+)\|", r" abs(\1) ", s).strip()   # |x-1| -> abs(x-1); x|x| -> x abs(x)
    return s


def leer_funcion(texto: str) -> sp.Expr:
    """Convierte el texto del estudiante en una expresión de SymPy en la variable x."""
    t = limpiar_texto(texto)
    m = re.match(r"^\s*(?:f\s*\(\s*x\s*\)|y)\s*=\s*(.+)$", t)
    if m:
        t = m.group(1)
    if not t:
        raise ValueError("No escribiste ninguna función.")
    expr = parse_expr(t, local_dict=LOCAL, transformations=TRANS, evaluate=True)
    libres = expr.free_symbols - {X} - set(PARAMS.values())
    if libres:
        raise ValueError("La función solo puede depender de x y de parámetros "
                         f"{', '.join(PARAM_NAMES)}; sobran: {', '.join(map(str, libres))}.")
    return expr


def parametros_de(expr: sp.Expr) -> List[sp.Symbol]:
    return sorted([s for s in expr.free_symbols if s != X], key=lambda s: s.name)


def latex(e) -> str:
    try:
        return sp.latex(e)
    except Exception:  # noqa: BLE001
        return str(e)


def bonito(e) -> str:
    """Texto legible (unicode) de un objeto de SymPy, en notación habitual en el aula."""
    if isinstance(e, sp.Set):
        return conjunto_texto(e)
    s = sp.sstr(e)
    s = s.replace("**", "^").replace("sqrt", "√").replace("pi", "π").replace("oo", "∞")
    s = s.replace("log(", "ln(").replace("*", "·").replace("exp(", "e^(")
    s = re.sub(r"(\w+|\([^()]*\))\^\(1/3\)", r"∛\1", s)
    s = re.sub(r"\bE\b", "e", s)                       # número de Euler
    s = s.replace("Abs(", "|").replace("LambertW(", "W(")
    if "|" in s:  # cerrar el valor absoluto de forma legible
        s = re.sub(r"\|([^()|]*)\)", r"|\1|", s)
    return s.replace("-", "−")                         # un único signo menos (U+2212) en toda la salida


def num_texto(v, dec: int = 4) -> str:
    try:
        if v in (sp.oo, sp.zoo):
            return "+∞"
        if v == -sp.oo:
            return "−∞"
        if isinstance(v, (float, np.floating)) or isinstance(v, sp.Float):
            fv = float(v)
            return f"{fv:.{dec}g}".replace("-", "−") if abs(fv) >= 1e-12 else "0"
        if isinstance(v, sp.Expr) and v.is_number:
            if v.is_Rational or v.is_Integer:
                return bonito(v)
            ex = bonito(v)
            fl = float(sp.N(v))
            if len(ex) <= 14:
                return f"{ex} ≈ {fl:.{dec}g}" if not v.is_Integer else ex
            return f"≈ {fl:.{dec}g}"
        return bonito(v)
    except Exception:  # noqa: BLE001
        return str(v)


def conjunto_texto(S: sp.Set) -> str:
    if S == sp.S.Reals:
        return "ℝ"
    if S is sp.S.EmptySet:
        return "∅"
    if isinstance(S, sp.Interval):
        a = "−∞" if S.start == -sp.oo else num_texto(S.start).split(" ≈")[0]
        b = "+∞" if S.end == sp.oo else num_texto(S.end).split(" ≈")[0]
        li = "(" if S.left_open or S.start == -sp.oo else "["
        ld = ")" if S.right_open or S.end == sp.oo else "]"
        return f"{li}{a}, {b}{ld}"
    if isinstance(S, sp.FiniteSet):
        return "{" + ", ".join(num_texto(v).split(" ≈")[0] for v in sorted(S, key=lambda z: float(sp.N(z)))) + "}"
    if isinstance(S, sp.Union):
        return " ∪ ".join(conjunto_texto(a) for a in S.args)
    if isinstance(S, sp.Complement):
        a, b = S.args
        return f"{conjunto_texto(a)} \\ {conjunto_texto(b)}"
    if isinstance(S, sp.ImageSet):
        lam = S.lamda
        n = lam.variables[0]
        k = sp.Symbol("k", integer=True)
        return "{" + bonito(lam.expr.subs(n, k)) + " : k ∈ ℤ}"
    return bonito(sp.sstr(S))


def componentes(S: sp.Set) -> List[sp.Interval]:
    """Intervalos conexos de un subconjunto de ℝ (se ignoran puntos aislados)."""
    if isinstance(S, sp.Interval):
        return [S]
    if isinstance(S, sp.Union):
        out = []
        for a in S.args:
            out += componentes(a)
        return sorted(out, key=lambda I: float(I.start) if I.start != -sp.oo else -1e300)
    if isinstance(S, sp.Complement):
        A, B = S.args
        if isinstance(B, sp.FiniteSet):
            res = []
            for I in componentes(A):
                pts = sorted([p for p in B if I.contains(p) == sp.true], key=lambda z: float(z))
                lo, lo_open = I.start, I.left_open
                for p in pts:
                    res.append(sp.Interval(lo, p, lo_open, True))
                    lo, lo_open = p, True
                res.append(sp.Interval(lo, I.end, lo_open, I.right_open))
            return [r for r in res if isinstance(r, sp.Interval) and r.measure != 0]
    return []


def raices_impares_reales(e: sp.Expr) -> sp.Expr:
    """b^(p/q) con q impar se interpreta como raíz real (convención del aula): ∛(-8) = -2."""
    def es(z):
        return isinstance(z, sp.Pow) and z.exp.is_Rational and not z.exp.is_integer and z.exp.q % 2 == 1 \
            and not (z.base.is_nonnegative is True)
    def rep(z):
        p = z.exp.p
        return sp.Abs(z.base) ** z.exp if p % 2 == 0 else sp.sign(z.base) * sp.Abs(z.base) ** z.exp
    return e.replace(es, rep)


def punto_prueba(a, b) -> float:
    """Punto interior del intervalo (a, b), que puede ser no acotado."""
    if a == -sp.oo and b == sp.oo:
        return 0.37
    if a == -sp.oo:
        return float(b) - 1.0 - abs(float(b)) * 0.1
    if b == sp.oo:
        return float(a) + 1.0 + abs(float(a)) * 0.1
    return (float(a) + float(b)) / 2.0


# ----------------------------------------------------------------------------------
# Estructuras de resultado
# ----------------------------------------------------------------------------------
@dataclass
class Propiedad:
    clave: str
    titulo: str
    resultado: str                       # texto corto para el panel
    pasos: List[str] = field(default_factory=list)  # justificación, paso a paso
    exacto: bool = True                  # False si procede de un respaldo numérico
    datos: Dict[str, Any] = field(default_factory=dict)  # para graficar


@dataclass
class Estudio:
    expr: sp.Expr
    props: Dict[str, Propiedad] = field(default_factory=dict)
    f_num: Optional[Callable] = None
    d1_num: Optional[Callable] = None
    d2_num: Optional[Callable] = None

    def __getitem__(self, k):
        return self.props[k]


# ----------------------------------------------------------------------------------
# Motor
# ----------------------------------------------------------------------------------
class MotorFunciones:
    """Estudio completo de f: D ⊆ ℝ → ℝ. Cada método devuelve una Propiedad."""

    VENTANA = 12.0  # semiancho de la ventana para conjuntos infinitos

    def __init__(self, expr: sp.Expr, ventana: float = VENTANA):
        if parametros_de(expr):
            raise ValueError("Asigna valores a los parámetros antes del estudio.")
        self.f_txt = expr
        expr = raices_impares_reales(expr)
        self.f = expr
        self.ventana = ventana
        d1 = sp.diff(expr, X)
        try:
            d1 = con_limite(sp.simplify, d1, segundos=3)
        except Exception:  # noqa: BLE001
            pass
        d2 = sp.diff(d1, X)
        try:
            d2 = con_limite(sp.simplify, d2, segundos=3)
        except Exception:  # noqa: BLE001
            pass
        self.d1, self.d2 = d1, d2
        self.fn = self._numerica(expr)
        self.d1n = self._numerica(self._sin_delta(d1))
        self.d2n = self._numerica(self._sin_delta(d2))
        self._dom: Optional[sp.Set] = None
        self._comps: Optional[List[sp.Interval]] = None
        self._crit: Optional[Tuple[List[Any], bool]] = None
        self._ceros: Optional[Tuple[List[Any], bool, str]] = None
        self._mono = None
        self._img = None
        try:
            T = con_limite(sp.periodicity, expr, X, segundos=3)
        except Exception:  # noqa: BLE001
            T = None
        self.periodo = self._periodo_fundamental(T) if (T is not None and T != 0 and T.is_positive) else None

    def _periodo_fundamental(self, T):
        """sp.periodicity puede devolver un múltiplo del período (2π para sen²x); se busca el menor T/k."""
        rng = np.random.default_rng(11)
        xs = rng.uniform(-5, 5, 25)
        mejor = T
        for k in range(2, 9):
            Tk = T / k
            try:
                a, b = self.fn(xs), self.fn(xs + float(Tk))
                ok = np.isfinite(a) & np.isfinite(b)
                if ok.sum() < 10 or not np.allclose(a[ok], b[ok], atol=1e-9, rtol=1e-9):
                    continue
                if con_limite(sp.simplify, self.f.subs(X, X + Tk) - self.f, segundos=3) == 0:
                    mejor = Tk
            except Exception:  # noqa: BLE001
                continue
        return mejor

    # ---------- numérico ----------
    @staticmethod
    def _sin_delta(e):
        return e.replace(lambda z: isinstance(z, sp.DiracDelta), lambda z: sp.Integer(0)) if e.has(sp.DiracDelta) else e

    @staticmethod
    def _raices_reales(e: sp.Expr) -> sp.Expr:
        """b**(p/q) con q impar -> raíz real (cbrt numérico)."""
        R = sp.Function("raiz_real")
        def es(z):
            return isinstance(z, sp.Pow) and z.exp.is_Rational and not z.exp.is_integer and z.exp.q % 2 == 1
        return e.replace(es, lambda z: R(z.base, z.exp.p, z.exp.q))

    @classmethod
    def _numerica(cls, e: sp.Expr, var=X) -> Callable:
        e2 = cls._raices_reales(e)
        def raiz_real(b, p, q):
            b = np.asarray(b, dtype=float)
            return np.sign(b) ** int(p) * np.abs(b) ** (float(p) / float(q))
        mods = [{"raiz_real": raiz_real}, "numpy"]
        try:
            import scipy.special  # noqa: F401
            mods = [{"raiz_real": raiz_real, "LambertW": lambda z: np.real(__import__("scipy.special", fromlist=["lambertw"]).lambertw(z))}, "numpy"]
        except Exception:  # noqa: BLE001
            pass
        try:
            g = sp.lambdify(var, e2, modules=mods)
        except Exception:  # noqa: BLE001  (p. ej. zoo en f'' de x^(1/3)(x−4))
            try:
                e3 = e2.subs({sp.zoo: sp.nan, sp.oo: sp.nan, -sp.oo: sp.nan})
                g = sp.lambdify(var, e3, modules=mods)
            except Exception:  # noqa: BLE001
                def g(xa, _e=e, _v=var):
                    return np.vectorize(lambda t: _seguro(_e, t, _v))(xa)

        def h(x):
            xa = np.asarray(x, dtype=float)
            with np.errstate(all="ignore"):
                try:
                    v = g(xa)
                except Exception:  # noqa: BLE001
                    v = np.vectorize(lambda t: _seguro(e, t, var))(xa)
                v = np.asarray(v)
                if np.iscomplexobj(v):
                    v = np.where(np.abs(v.imag) < 1e-12, v.real, np.nan)
                v = v.astype(float)
                if v.shape == () and xa.shape != ():
                    v = np.full(xa.shape, float(v))
                return v
        return h

    def _casi_cero(self, g: Callable) -> bool:
        """g ≡ 0 donde está definida (p. ej. f' de |x|/x, que es 0 salvo en x = 0)."""
        xs = np.random.default_rng(5).uniform(-self.ventana, self.ventana, 400)
        v = g(xs)
        v = v[np.isfinite(v)]
        return v.size > 50 and bool(np.all(np.abs(v) < 1e-12))

    def valor(self, x: float) -> float:
        v = self.fn(np.array([x]))[0]
        return float(v) if np.isfinite(v) else float("nan")

    # ---------- dominio ----------
    def condiciones_dominio(self) -> List[str]:
        conds: List[str] = []
        vistos = set()
        for sub in sp.preorder_traversal(self.f):
            txt = None
            if isinstance(sub, sp.Pow) and sub.exp.is_negative and not (sub.exp.is_Rational and sub.exp.q % 2 == 0):
                txt = f"Denominador distinto de cero: {bonito(sub.base)} ≠ 0"
            elif isinstance(sub, sp.Pow) and sub.exp.is_Rational and not sub.exp.is_integer and sub.exp.q % 2 == 0:
                txt = (f"Radicando de una raíz par en el denominador, positivo: {bonito(sub.base)} > 0"
                       if sub.exp.is_negative else
                       f"Radicando de una raíz par no negativo: {bonito(sub.base)} ≥ 0")
            elif isinstance(sub, sp.log):
                txt = f"Argumento del logaritmo positivo: {bonito(sub.args[0])} > 0"
            elif isinstance(sub, (sp.tan, sp.sec)):
                txt = f"cos({bonito(sub.args[0])}) ≠ 0"
            elif isinstance(sub, (sp.cot, sp.csc)):
                txt = f"sen({bonito(sub.args[0])}) ≠ 0"
            elif isinstance(sub, (sp.asin, sp.acos)):
                txt = f"Argumento entre −1 y 1: −1 ≤ {bonito(sub.args[0])} ≤ 1"
            if txt and txt not in vistos:
                vistos.add(txt)
                conds.append(txt)
        return conds

    def dominio_conjunto(self) -> sp.Set:
        if self._dom is None:
            try:
                self._dom = con_limite(continuous_domain, self.f, X, sp.S.Reals, segundos=5)
            except Exception:  # noqa: BLE001
                self._dom = sp.S.Reals
        return self._dom

    def region(self) -> sp.Set:
        """Región de estudio: el dominio, o un período si f es periódica."""
        D = self.dominio_conjunto()
        if self.periodo is not None:
            P = sp.Interval(0, self.periodo)
            try:
                R = con_limite(lambda: sp.Intersection(D, P).doit(), segundos=4)
                if componentes(R):
                    return R
            except Exception:  # noqa: BLE001
                pass
            try:
                if isinstance(D, sp.Complement) and D.args[0] == sp.S.Reals:
                    excl = con_limite(lambda: sp.Intersection(D.args[1], P).doit(), segundos=4)
                    if isinstance(excl, sp.FiniteSet) or excl is sp.S.EmptySet:
                        return sp.Complement(P, excl, evaluate=False) if excl is not sp.S.EmptySet else P
            except Exception:  # noqa: BLE001
                pass
            return P
        return D

    def comps(self) -> List[sp.Interval]:
        if self._comps is None:
            R = self.region()
            c = componentes(R)
            if not c:
                try:
                    W = con_limite(lambda: sp.Intersection(R, sp.Interval(-self.ventana, self.ventana)).doit(), segundos=4)
                    c = componentes(W)
                except Exception:  # noqa: BLE001
                    c = []
            self._comps = c or [sp.Interval(-self.ventana, self.ventana)]
        return self._comps

    def nota_region(self) -> str:
        if self.periodo is None:
            return ""
        return f" (en un período, [0, {num_texto(self.periodo).split(' ≈')[0]}]; se repite con período {num_texto(self.periodo).split(' ≈')[0]})"

    def dominio(self) -> Propiedad:
        D = self.dominio_conjunto()
        conds = self.condiciones_dominio()
        pasos = ["El dominio es el conjunto de los x reales para los que f(x) es un número real."]
        if conds:
            pasos.append("Se exige:")
            pasos += ["• " + c for c in conds]
        else:
            pasos.append("La expresión no tiene denominadores, raíces pares, logaritmos ni "
                         "funciones con restricción: está definida para todo x real.")
        pasos.append(f"Reuniendo las condiciones: Dom f = {conjunto_texto(D)}.")
        return Propiedad("dominio", "Dominio", conjunto_texto(D), pasos, True, {"conjunto": D})

    # ---------- conjuntos de soluciones ----------
    def _finitos(self, S: sp.Set) -> Tuple[List[sp.Expr], bool]:
        if isinstance(S, sp.FiniteSet):
            return sorted([v for v in S if v.is_real is not False], key=lambda z: float(sp.N(z))), True
        if S is sp.S.EmptySet:
            return [], True
        lo, hi = (0, self.periodo) if self.periodo is not None else (-self.ventana, self.ventana)
        T = con_limite(lambda: sp.Intersection(S, sp.Interval(lo, hi)).doit(), segundos=4)
        if isinstance(T, sp.FiniteSet):
            return sorted(list(T), key=lambda z: float(sp.N(z))), False
        if T is sp.S.EmptySet:
            return [], False
        raise ValueError("conjunto no enumerable")

    def _raices_numericas(self, g: Callable) -> List[float]:
        res = []
        for I in self.comps():
            a = -self.ventana if I.start == -sp.oo else float(I.start)
            b = self.ventana if I.end == sp.oo else float(I.end)
            xs = np.linspace(a, b, 4001)[1:-1]
            ys = g(xs)
            for i in range(len(xs) - 1):
                u, v, fu, fv = xs[i], xs[i + 1], ys[i], ys[i + 1]
                if not (np.isfinite(fu) and np.isfinite(fv)):
                    continue
                if fu == 0:
                    vecinos = [ys[j] for j in (i - 1, i + 1) if 0 <= j < len(ys) and np.isfinite(ys[j])]
                    if all(v != 0 for v in vecinos):          # solo ceros aislados, no tramos donde g ≡ 0
                        res.append(float(u))
                elif fu * fv < 0:
                    for _ in range(80):
                        m = 0.5 * (u + v)
                        fm = g(np.array([m]))[0]
                        if not np.isfinite(fm):
                            break
                        if fu * fm <= 0:
                            v, fv = m, fm
                        else:
                            u, fu = m, fm
                    r = 0.5 * (u + v)
                    if abs(g(np.array([r]))[0]) < 1e-6:
                        res.append(float(r))
        out = []
        for r in sorted(res):
            if not out or abs(r - out[-1]) > 1e-6:
                out.append(r)
        return out

    def ceros_lista(self) -> Tuple[List[Any], bool, str]:
        if self._ceros is None:
            D = self.dominio_conjunto()
            try:
                S = con_limite(sp.solveset, self.f, X, D, segundos=5)
                if isinstance(S, sp.ConditionSet):
                    raise ValueError
                pts, completo = self._finitos(S)
                nota = "" if completo else f"en un período; en general, x ∈ {conjunto_texto(S)}"
                self._ceros = (pts, True, nota)
            except Exception:  # noqa: BLE001
                self._ceros = ([sp.Float(r, 10) for r in self._raices_numericas(self.fn)], False,
                               "aproximados numéricamente")
        return self._ceros

    def criticos(self) -> Tuple[List[Any], bool]:
        if self._crit is not None:
            return self._crit
        D = self.dominio_conjunto()
        exacto = True
        if self.d1 == 0 or self._casi_cero(self.d1n):
            self._crit = ([], True)
            return self._crit
        try:
            S = con_limite(sp.solveset, self._sin_delta(self.d1), X, D, segundos=5)
            if isinstance(S, sp.ConditionSet):
                raise ValueError
            pts, _ = self._finitos(S)
        except Exception:  # noqa: BLE001
            pts = [sp.Float(r, 10) for r in self._raices_numericas(self.d1n)]
            exacto = False
        try:  # puntos del dominio donde f' no existe (picos, tangentes verticales)
            D1 = con_limite(continuous_domain, self._sin_delta(self.d1), X, D, segundos=4)
            sing = sp.Complement(D, D1)
            if isinstance(sing, sp.FiniteSet):
                pts += list(sing)
        except Exception:  # noqa: BLE001
            pass
        for a in self.f.atoms(sp.Abs):                     # puntos angulosos: |g(x)| con g(x) = 0
            try:
                Z = con_limite(sp.solveset, a.args[0], X, D, segundos=3)
                if isinstance(Z, sp.FiniteSet):
                    pts += [z for z in Z if z.is_real]
            except Exception:  # noqa: BLE001
                pass
        pts = sorted(set(pts), key=lambda z: float(sp.N(z)))
        self._crit = (pts, exacto)
        return self._crit

    # ---------- tramos de signo ----------
    def _intervalos_signo(self, g: Callable, cortes: List[Any]):
        """[(u, v, signo, índice de componente)] cortando cada componente por 'cortes'."""
        out = []
        for ci, I in enumerate(self.comps()):
            a, b = I.start, I.end
            if a == b:
                continue
            fa = -math.inf if a == -sp.oo else float(sp.N(a))
            fb = math.inf if b == sp.oo else float(sp.N(b))
            internos = [c for c in cortes if fa + 1e-12 < float(sp.N(c)) < fb - 1e-12]
            bordes = [a] + internos + [b]
            for u, v in zip(bordes[:-1], bordes[1:]):
                ts = [punto_prueba(u, v)]
                if u != -sp.oo and v != sp.oo:
                    lo, hi = float(sp.N(u)), float(sp.N(v))
                    ts += [lo + 0.25 * (hi - lo), lo + 0.75 * (hi - lo)]
                vals = g(np.array(ts))
                vals = vals[np.isfinite(vals)]
                if vals.size == 0:
                    s = 0
                else:
                    med = float(np.median(vals))
                    s = 0 if abs(med) < 1e-11 else int(np.sign(med))
                out.append((u, v, s, ci))
        return out

    @staticmethod
    def _fusionar(tramos, no_cruzar=()):
        nc = {float(sp.N(p)) for p in no_cruzar}
        res = []
        for u, v, s, ci in tramos:
            if res and res[-1][2] == s and res[-1][3] == ci and res[-1][1] == u and \
                    (u in (-sp.oo, sp.oo) or all(abs(float(sp.N(u)) - z) > 1e-9 for z in nc)):
                res[-1] = (res[-1][0], v, s, ci)
            else:
                res.append((u, v, s, ci))
        return res

    def monotonia_tramos(self):
        if self._mono is None:
            crit, _ = self.criticos()
            self._mono = self._intervalos_signo(self.d1n, crit)
        return self._mono

    def _iv(self, u, v) -> str:
        a = "−∞" if u == -sp.oo else num_texto(u).split(" ≈")[0]
        b = "+∞" if v == sp.oo else num_texto(v).split(" ≈")[0]
        return f"({a}, {b})"

    def monotonia(self) -> Propiedad:
        crit, exacto = self.criticos()
        tramos = self.monotonia_tramos()
        fus = self._fusionar(tramos)
        crece = [self._iv(u, v) for u, v, s, _ in fus if s > 0]
        decrece = [self._iv(u, v) for u, v, s, _ in fus if s < 0]
        const = [self._iv(u, v) for u, v, s, _ in fus if s == 0]
        pasos = [f"Derivada: f'(x) = {bonito(self.d1)}.",
                 "Puntos críticos (f'(x) = 0 o f' no existe, dentro del dominio): "
                 + (", ".join(num_texto(c) for c in crit) if crit else "no hay") + "."]
        for u, v, s, _ in tramos:
            t = punto_prueba(u, v)
            pasos.append(f"En {self._iv(u, v)}: f'({t:.3g}) {'>' if s > 0 else '<' if s < 0 else '='} 0 → "
                         f"{'crece' if s > 0 else 'decrece' if s < 0 else 'constante'}.")
        if len(self.comps()) > 1 and self.periodo is None:
            pasos.append("El dominio tiene varios intervalos: la monotonía se enuncia en cada uno por separado "
                         "(no se puede «saltar» un punto que no está en el dominio).")
        res = []
        if crece:
            res.append("crece en " + " ∪ ".join(crece))
        if decrece:
            res.append("decrece en " + " ∪ ".join(decrece))
        if const:
            res.append("constante en " + " ∪ ".join(const))
        exacto = exacto and not any(isinstance(c, sp.Float) for c in crit)
        return Propiedad("monotonia", "Monotonía", "; ".join(res) + self.nota_region() if res else "—",
                         pasos, exacto, {"tramos": [(float(sp.N(u)) if u != -sp.oo else -math.inf,
                                                     float(sp.N(v)) if v != sp.oo else math.inf, s)
                                                    for u, v, s, _ in tramos]})

    def _punto(self, c, v) -> str:
        return f"({num_texto(c).split(' ≈')[0]}, {num_texto(v).split(' ≈')[0]})"

    def _extremos_datos(self):
        crit, exacto = self.criticos()
        tramos = self.monotonia_tramos()
        D = self.dominio_conjunto()
        maxs, mins, pasos = [], [], []
        for c in crit:
            if D.contains(c) != sp.true:
                continue
            fc_ = float(sp.N(c))
            izq = [s for u, v, s, _ in tramos if v != sp.oo and abs(float(sp.N(v)) - fc_) < 1e-9]
            der = [s for u, v, s, _ in tramos if u != -sp.oo and abs(float(sp.N(u)) - fc_) < 1e-9]
            if not izq or not der:
                continue
            fc = sp.nsimplify(self.f.subs(X, c)) if isinstance(c, sp.Float) else sp.simplify(self.f.subs(X, c))
            if isinstance(c, sp.Float):
                fc = sp.Float(self.valor(float(c)), 10)
            if izq[0] > 0 and der[0] < 0:
                maxs.append((c, fc))
                pasos.append(f"x = {num_texto(c)}: f' pasa de + a − → máximo relativo, f = {num_texto(fc)}.")
            elif izq[0] < 0 and der[0] > 0:
                mins.append((c, fc))
                pasos.append(f"x = {num_texto(c)}: f' pasa de − a + → mínimo relativo, f = {num_texto(fc)}.")
            else:
                pasos.append(f"x = {num_texto(c)}: f' no cambia de signo → no es extremo.")
        if self.periodo is not None and D.contains(0) == sp.true:
            eps = 1e-4
            a, b = self.d1n(np.array([-eps, eps]))
            v0 = sp.simplify(self.f.subs(X, 0))
            if a > 1e-9 and b < -1e-9:
                maxs = [(sp.Integer(0), v0)] + maxs + [(self.periodo, v0)]
                pasos.append(f"x = 0 (y x = {num_texto(self.periodo)}, un período después): f' pasa de + a − → máximo relativo, f = {num_texto(v0)}.")
            elif a < -1e-9 and b > 1e-9:
                mins = [(sp.Integer(0), v0)] + mins + [(self.periodo, v0)]
                pasos.append(f"x = 0 (y x = {num_texto(self.periodo)}, un período después): f' pasa de − a + → mínimo relativo, f = {num_texto(v0)}.")
        return maxs, mins, pasos, exacto

    def extremos(self) -> Propiedad:
        maxs, mins, pasos0, exacto = self._extremos_datos()
        pasos = ["Se clasifican los puntos críticos por el cambio de signo de f' (criterio de la primera derivada)."] + pasos0
        partes = []
        if maxs:
            partes.append("máximo relativo en " + ", ".join(self._punto(c, v) for c, v in maxs))
        if mins:
            partes.append("mínimo relativo en " + ", ".join(self._punto(c, v) for c, v in mins))
        try:
            R = self.imagen_conjunto()[0]
            for c, v in maxs:
                if R.sup == v and R.contains(v) == sp.true:
                    pasos.append(f"El máximo en x = {num_texto(c)} es absoluto: es el mayor valor de la imagen.")
            for c, v in mins:
                if R.inf == v and R.contains(v) == sp.true:
                    pasos.append(f"El mínimo en x = {num_texto(c)} es absoluto: es el menor valor de la imagen.")
            if not self.periodo:
                for e in ([R.inf] if R.contains(R.inf) == sp.true and all(v != R.inf for _, v in mins) else []):
                    pasos.append(f"El valor mínimo {num_texto(e)} se alcanza en un borde del dominio (extremo absoluto no relativo).")
                for e in ([R.sup] if R.contains(R.sup) == sp.true and all(v != R.sup for _, v in maxs) else []):
                    pasos.append(f"El valor máximo {num_texto(e)} se alcanza en un borde del dominio (extremo absoluto no relativo).")
        except Exception:  # noqa: BLE001
            pass
        return Propiedad("extremos", "Extremos relativos",
                         ("; ".join(partes) + self.nota_region()) if partes else "no tiene extremos relativos",
                         pasos, exacto, {"max": [(float(sp.N(c)), float(sp.N(v))) for c, v in maxs],
                                         "min": [(float(sp.N(c)), float(sp.N(v))) for c, v in mins]})

    # ---------- imagen ----------
    def _limite_lado(self, c, lado):
        if c in (-sp.oo, sp.oo):
            return self._limite_infinito(c)
        return con_limite(sp.limit, self.f, X, c, lado, segundos=4)

    def _limite_infinito(self, c):
        """Límite en ±∞ calculado como límite en +∞ de f(±t), con t > 0, y contrastado numéricamente.

        Evita errores de SymPy como lim_{x→−∞} 2^x = ∞ (SymPy 1.14), que sí resuelve bien 2^(−t), t→∞."""
        t = sp.Symbol("t", positive=True)
        g = self.f.subs(X, t if c == sp.oo else -t)
        L = con_limite(sp.limit, g, t, sp.oo, segundos=4)
        sg = 1.0 if c == sp.oo else -1.0
        with np.errstate(all="ignore"):
            v = self.fn(np.array([sg * 30.0, sg * 60.0, sg * 120.0]))
        if not np.all(np.isfinite(v)) or isinstance(L, sp.AccumBounds) or L.has(sp.AccumBounds):
            return L
        if L in (sp.oo, -sp.oo):
            crece = (v[2] > v[1] > v[0]) if L == sp.oo else (v[2] < v[1] < v[0])
            if not crece and abs(v[2] - v[1]) < 1e-6 * max(1.0, abs(v[2])):
                return sp.nsimplify(round(float(v[2]), 10), rational=False)   # contradicción: se usa el valor numérico
            return L
        try:
            Lf = float(L)
            if abs(v[2] - Lf) > 1e-3 * max(1.0, abs(Lf)) and abs(v[2]) > 1e6:
                return sp.oo if v[2] > 0 else -sp.oo
        except TypeError:
            pass
        return L

    def _imagen_por_tramos(self) -> sp.Set:
        """Imagen como unión de las imágenes de los tramos monótonos (f continua en cada uno)."""
        return sp.Union(*self._piezas_imagen())

    def _piezas_imagen(self) -> List[sp.Set]:
        """Imagen de cada tramo monótono, en el orden de los tramos."""
        D = self.dominio_conjunto()
        piezas = []
        for u, v, s, ci in self.monotonia_tramos():
            def borde(c, lado):
                if c not in (-sp.oo, sp.oo) and D.contains(c) == sp.true:
                    if isinstance(c, sp.Float):
                        return sp.Float(self.valor(float(c)), 10), False
                    return sp.simplify(self.f.subs(X, c)), False
                L = self._limite_lado(c, lado)
                if isinstance(L, sp.AccumBounds) or L.has(sp.AccumBounds) or L is sp.nan or L == sp.zoo:
                    raise ValueError("límite oscilante")
                return L, True
            Lu, ou = borde(u, "+")
            Lv, ov = borde(v, "-")
            if s == 0:
                piezas.append(sp.FiniteSet(Lu))
                continue
            lo, hi, olo, ohi = (Lu, Lv, ou, ov) if s > 0 else (Lv, Lu, ov, ou)
            piezas.append(sp.Interval(lo, hi, olo or lo == -sp.oo, ohi or hi == sp.oo))
        return piezas

    @staticmethod
    def _contiene_num(S: sp.Set, y: float, tol: float = 1e-6, exacto: bool = False) -> Optional[bool]:
        """¿y ∈ S? con tolerancia numérica; None si S no es una unión de intervalos y puntos.

        exacto=True: y es un valor alcanzado (en un punto crítico); un borde abierto no lo contiene."""
        if S is sp.S.EmptySet:
            return False
        partes = [S] if not isinstance(S, sp.Union) else list(S.args)
        for P in partes:
            if isinstance(P, sp.Interval):
                a = -math.inf if P.start == -sp.oo else float(sp.N(P.start))
                b = math.inf if P.end == sp.oo else float(sp.N(P.end))
                if exacto:
                    ta, tb = 1e-9 * max(1, abs(a)) if math.isfinite(a) else 0, 1e-9 * max(1, abs(b)) if math.isfinite(b) else 0
                    dentro_a = y > a + ta if P.left_open else y >= a - ta
                    dentro_b = y < b - tb if P.right_open else y <= b + tb
                    if dentro_a and dentro_b:
                        return True
                elif a - tol * max(1, abs(a)) <= y <= b + tol * max(1, abs(b)):
                    return True
            elif isinstance(P, sp.FiniteSet):
                if any(abs(float(sp.N(v)) - y) <= tol * max(1, abs(y)) for v in P):
                    return True
            elif P is sp.S.Reals:
                return True
            else:
                return None
        return False

    def _imagen_creible(self, R: sp.Set) -> bool:
        """Contrasta una imagen simbólica con valores de f: muestras del dominio y valores en los puntos críticos.

        SymPy puede omitir valores alcanzados (p. ej. function_range(x²e⁻ˣ) = (0, ∞), sin el mínimo 0)."""
        ys = []
        for I in self.comps():
            a = -40.0 if I.start == -sp.oo else float(sp.N(I.start))
            b = 40.0 if I.end == sp.oo else float(sp.N(I.end))
            xs = np.linspace(a, b, 801)
            ys += list(self.fn(xs))
        exactos = []
        try:
            for c in self.criticos()[0]:
                if self.dominio_conjunto().contains(c) == sp.true:
                    exactos.append(self.valor(float(sp.N(c))))
        except Exception:  # noqa: BLE001
            pass
        for y in [v for v in exactos if math.isfinite(v)]:
            if self._contiene_num(R, y, exacto=True) is False:
                return False
        ys = [y for y in ys if math.isfinite(y) and abs(y) < 1e8]
        for y in ys:
            r = self._contiene_num(R, y)
            if r is None:
                return True        # no verificable numéricamente: se confía en el resultado simbólico
            if not r:
                return False
        return True

    def _imagen_numerica(self) -> sp.Set:
        """Último recurso: muestreo amplio; detecta crecimiento sin cota comparando dos ventanas."""
        def extremos(W):
            xs = np.linspace(-W, W, 200001)
            ys = self.fn(xs)
            ys = ys[np.isfinite(ys)]
            return (float(ys.min()), float(ys.max())) if ys.size else (math.nan, math.nan)
        lo1, hi1 = extremos(50.0)
        lo2, hi2 = extremos(500.0)
        if math.isnan(lo2):
            return sp.S.EmptySet
        sin_cota_sup = hi2 > 1e6 or (hi2 > 5 * max(hi1, 1.0) and hi2 > 100)
        sin_cota_inf = lo2 < -1e6 or (lo2 < 5 * min(lo1, -1.0) and lo2 < -100)
        a = -sp.oo if sin_cota_inf else sp.Float(lo2, 4)
        b = sp.oo if sin_cota_sup else sp.Float(hi2, 4)
        return sp.Interval(a, b)

    def imagen_conjunto(self) -> Tuple[sp.Set, bool]:
        if self._img is not None:
            return self._img
        D = self.dominio_conjunto()
        R = None
        try:
            R0 = con_limite(function_range, self.f, X, D, segundos=6)
            if isinstance(R0, sp.Set) and not R0.has(sp.ConditionSet, sp.ImageSet) and self._imagen_creible(R0):
                R = (R0, True)
        except Exception:  # noqa: BLE001
            pass
        if R is None:
            try:
                crit, ex = self.criticos()
                R1 = con_limite(self._imagen_por_tramos, segundos=20)
                if R1.has(sp.AccumBounds) or not self._imagen_creible(R1):
                    raise ValueError("imagen por tramos no verificada")
                R = (R1, ex)
            except Exception:  # noqa: BLE001
                R = None
        if R is None:
            R = (self._imagen_numerica(), False)
        self._img = R
        return R

    def imagen(self) -> Propiedad:
        R, exacto = self.imagen_conjunto()
        pasos = ["La imagen (recorrido) es el conjunto de valores y = f(x) que toma f en su dominio.",
                 "En cada tramo donde f es continua y monótona, f recorre todos los valores entre los de sus "
                 "extremos (o sus límites en los bordes); la imagen es la unión de esos recorridos."]
        try:
            if D_sup := (self.dominio_conjunto().sup == sp.oo):
                pasos.append(f"lim x→+∞ f = {num_texto(self._limite_lado(sp.oo, '-'))}.")
            if self.dominio_conjunto().inf == -sp.oo:
                pasos.append(f"lim x→−∞ f = {num_texto(self._limite_lado(-sp.oo, '+'))}.")
        except Exception:  # noqa: BLE001
            pass
        ext = self._extremos_datos()
        for c, v in ext[0]:
            pasos.append(f"Máximo relativo: f({num_texto(c).split(' ≈')[0]}) = {num_texto(v)}.")
        for c, v in ext[1]:
            pasos.append(f"Mínimo relativo: f({num_texto(c).split(' ≈')[0]}) = {num_texto(v)}.")
        pasos.append(f"Im f = {conjunto_texto(R)}" + ("" if exacto else " (estimación numérica)") + ".")
        return Propiedad("imagen", "Imagen (recorrido)", conjunto_texto(R), pasos, exacto, {"conjunto": R})

    # ---------- ceros, interceptos, signo ----------
    def ceros(self) -> Propiedad:
        pts, exacto, nota = self.ceros_lista()
        pasos = [f"Se resuelve f(x) = 0, es decir, {bonito(self.f_txt)} = 0, con x en el dominio."]
        num, den = sp.fraction(sp.together(self.f))
        if den != 1:
            pasos.append(f"Un cociente se anula solo si se anula el numerador ({bonito(num)} = 0) "
                         "en un punto donde el denominador no se anula.")
        txt = ", ".join(num_texto(p).split(" ≈")[0] if exacto else num_texto(p) for p in pts) or "no tiene"
        pasos.append("Ceros: " + txt + (f" ({nota})" if nota else "") + ".")
        return Propiedad("ceros", "Ceros (raíces)", txt + (f"  ({nota})" if nota else ""), pasos, exacto,
                         {"ceros": [float(sp.N(p)) for p in pts]})

    def interceptos(self) -> Propiedad:
        D = self.dominio_conjunto()
        pasos = []
        if D.contains(0) == sp.true:
            y0 = sp.simplify(self.f.subs(X, 0))
            ey = f"(0, {num_texto(y0).split(' ≈')[0]})"
            pasos.append(f"Con el eje Y: x = 0 está en el dominio y f(0) = {num_texto(y0)} → punto {ey}.")
            ydat = float(sp.N(y0))
        else:
            pasos.append("Con el eje Y: x = 0 no pertenece al dominio → la gráfica no corta al eje Y.")
            ey, ydat = "no corta", None
        pts, exacto, nota = self.ceros_lista()
        ex = ", ".join(f"({num_texto(p).split(' ≈')[0] if exacto else num_texto(p)}, 0)" for p in pts) or "no corta"
        pasos.append("Con el eje X: son los ceros de f → " + ex + (f" ({nota})" if nota else "") + ".")
        return Propiedad("interceptos", "Interceptos con los ejes", f"eje Y: {ey}; eje X: {ex}", pasos, exacto,
                         {"y0": ydat, "ceros": [float(sp.N(p)) for p in pts]})

    def signo(self) -> Propiedad:
        pts, exacto, _ = self.ceros_lista()
        tramos = self._intervalos_signo(self.fn, pts)
        fus = self._fusionar(tramos, no_cruzar=pts)
        pos = [self._iv(u, v) for u, v, s, _ in fus if s > 0]
        neg = [self._iv(u, v) for u, v, s, _ in fus if s < 0]
        pasos = ["Los ceros y los puntos que no están en el dominio dividen la recta en intervalos; en cada uno "
                 "f no cambia de signo (es continua y no se anula), así que basta un punto de prueba."]
        for u, v, s, _ in tramos:
            t = punto_prueba(u, v)
            pasos.append(f"En {self._iv(u, v)}: f({t:.3g}) {'>' if s > 0 else '<' if s < 0 else '='} 0.")
        res = []
        if pos:
            res.append("f > 0 en " + " ∪ ".join(pos))
        if neg:
            res.append("f < 0 en " + " ∪ ".join(neg))
        return Propiedad("signo", "Signo", ("; ".join(res) + self.nota_region()) if res else "f = 0", pasos, exacto,
                         {"tramos": [(float(sp.N(u)) if u != -sp.oo else -math.inf,
                                      float(sp.N(v)) if v != sp.oo else math.inf, s) for u, v, s, _ in tramos]})

    # ---------- simetría ----------
    def _dominio_simetrico(self) -> bool:
        D = self.dominio_conjunto()
        if D == sp.S.Reals:
            return True
        muestras = list(np.random.default_rng(7).uniform(-self.ventana, self.ventana, 120))
        for I in self.comps() if self.periodo is None else componentes(D) or []:
            for e in (I.start, I.end):
                if e not in (-sp.oo, sp.oo):
                    fe = float(sp.N(e))
                    muestras += [fe, fe + 1e-7, fe - 1e-7]
        try:
            for t in muestras:
                a = D.contains(sp.Float(t, 15))
                b = D.contains(sp.Float(-t, 15))
                if a in (sp.true, sp.false) and b in (sp.true, sp.false) and a != b:
                    return False
        except Exception:  # noqa: BLE001
            return True
        return True

    def paridad(self) -> Propiedad:
        D = self.dominio_conjunto()
        menos = self.f.subs(X, -X)
        pasos = ["f es par si f(−x) = f(x) e impar si f(−x) = −f(x) para todo x del dominio; "
                 "para ello el dominio debe ser simétrico respecto de 0."]
        simetrico = self._dominio_simetrico()
        if not simetrico:
            pasos.append(f"El dominio {conjunto_texto(D)} no es simétrico → f no es par ni impar.")
            return Propiedad("paridad", "Simetría (paridad)", "ni par ni impar (dominio no simétrico)", pasos, True,
                             {"tipo": "ninguna"})
        try:
            pasos.append(f"f(−x) = {bonito(con_limite(sp.simplify, menos, segundos=3))}.")
        except Exception:  # noqa: BLE001
            pasos.append(f"f(−x) = {bonito(menos)}.")
        tipo = "ninguna"
        try:
            if con_limite(sp.simplify, menos - self.f, segundos=4) == 0:
                tipo = "par"
            elif con_limite(sp.simplify, menos + self.f, segundos=4) == 0:
                tipo = "impar"
        except Exception:  # noqa: BLE001
            xs = np.random.default_rng(1).uniform(-5, 5, 40)
            a, b = self.fn(xs), self.fn(-xs)
            ok = np.isfinite(a) & np.isfinite(b)
            if ok.any() and np.allclose(a[ok], b[ok], atol=1e-9):
                tipo = "par"
            elif ok.any() and np.allclose(a[ok], -b[ok], atol=1e-9):
                tipo = "impar"
        if tipo == "par":
            pasos.append("f(−x) = f(x) → f es PAR: su gráfica es simétrica respecto del eje Y.")
            res = "par (simétrica respecto del eje Y)"
        elif tipo == "impar":
            pasos.append("f(−x) = −f(x) → f es IMPAR: su gráfica es simétrica respecto del origen.")
            res = "impar (simétrica respecto del origen)"
        else:
            for x0 in (1, 2, 3):
                if D.contains(x0) == sp.true and D.contains(-x0) == sp.true:
                    a, b = self.f.subs(X, x0), self.f.subs(X, -x0)
                    pasos.append(f"Contraejemplo: f({x0}) = {num_texto(sp.simplify(a))} y f(−{x0}) = "
                                 f"{num_texto(sp.simplify(b))}: no son iguales ni opuestos.")
                    break
            res = "ni par ni impar"
        if self.periodo is not None:
            pasos.append(f"Además es periódica: f(x + T) = f(x) con período T = {num_texto(self.periodo)}.")
            res += f"; periódica, T = {num_texto(self.periodo).split(' ≈')[0]}"
        return Propiedad("paridad", "Simetría (paridad)", res, pasos, True, {"tipo": tipo})

    # ---------- concavidad ----------
    def concavidad(self) -> Propiedad:
        D = self.dominio_conjunto()
        d2 = self._sin_delta(self.d2)
        if d2 == 0:
            return Propiedad("concavidad", "Concavidad e inflexión",
                             "f'' = 0: la gráfica está formada por rectas; no es cóncava ni tiene inflexión",
                             ["f''(x) = 0 en todo punto donde existe."], True, {"inflexion": []})
        try:
            S = con_limite(sp.solveset, d2, X, D, segundos=5)
            if isinstance(S, sp.ConditionSet):
                raise ValueError
            pts, _ = self._finitos(S)
            exacto = True
        except Exception:  # noqa: BLE001
            pts = [sp.Float(r, 10) for r in self._raices_numericas(self.d2n)]
            exacto = False
        tramos = self._intervalos_signo(self.d2n, pts)
        fus = self._fusionar(tramos)
        arr = [self._iv(u, v) for u, v, s, _ in fus if s > 0]
        abj = [self._iv(u, v) for u, v, s, _ in fus if s < 0]
        infl = []
        for c in pts:
            fc_ = float(sp.N(c))
            izq = [s for u, v, s, _ in tramos if v != sp.oo and abs(float(sp.N(v)) - fc_) < 1e-9]
            der = [s for u, v, s, _ in tramos if u != -sp.oo and abs(float(sp.N(u)) - fc_) < 1e-9]
            if izq and der and izq[0] * der[0] < 0 and D.contains(c) == sp.true:
                val = sp.simplify(self.f.subs(X, c)) if not isinstance(c, sp.Float) else sp.Float(self.valor(float(c)), 10)
                infl.append((c, val))
        pasos = [f"f''(x) = {bonito(d2)}.",
                 "f es cóncava hacia arriba (convexa) donde f'' > 0 y cóncava hacia abajo donde f'' < 0; "
                 "en los puntos del dominio donde f'' cambia de signo hay inflexión."]
        for u, v, s, _ in tramos:
            pasos.append(f"En {self._iv(u, v)}: f'' {'>' if s > 0 else '<' if s < 0 else '='} 0.")
        res = []
        if arr:
            res.append("cóncava hacia arriba en " + " ∪ ".join(arr))
        if abj:
            res.append("cóncava hacia abajo en " + " ∪ ".join(abj))
        if infl:
            res.append("inflexión en " + ", ".join(self._punto(c, v) for c, v in infl))
        return Propiedad("concavidad", "Concavidad e inflexión", ("; ".join(res) + self.nota_region()) if res else "—",
                         pasos, exacto, {"inflexion": [(float(sp.N(c)), float(sp.N(v))) for c, v in infl]})

    # ---------- asíntotas ----------
    @staticmethod
    def _real_finito(L) -> bool:
        return isinstance(L, sp.Expr) and not isinstance(L, sp.AccumBounds) and L.is_number and L.is_finite \
            and L.is_real is not False

    def asintotas(self) -> Propiedad:
        D = self.dominio_conjunto()
        verticales, huecos, pasos = [], [], []
        candidatos = set()
        for I in self.comps():
            for e in (I.start, I.end):
                if e not in (-sp.oo, sp.oo):
                    candidatos.add(e)
        for c in sorted(candidatos, key=lambda z: float(sp.N(z))):
            if D.contains(c) == sp.true:
                continue
            lims = []
            for lado in ("-", "+"):
                try:
                    lims.append(self._limite_lado(c, lado))
                except Exception:  # noqa: BLE001
                    lims.append(None)
            ct = num_texto(c).split(" ≈")[0]
            def lt(L):
                return "?" if L is None else ("no existe" if isinstance(L, sp.AccumBounds) or L == sp.zoo else num_texto(L))
            if any(L in (sp.oo, -sp.oo, sp.zoo) for L in lims if L is not None):
                verticales.append(c)
                pasos.append(f"x = {ct}: lim x→{ct}⁻ f = {lt(lims[0])}, lim x→{ct}⁺ f = {lt(lims[1])} → asíntota vertical.")
            elif all(self._real_finito(L) for L in lims) and lims[0] == lims[1]:
                lados = sum(1 for I in self.comps() if I.start == c or I.end == c)
                if lados == 2:
                    huecos.append((c, lims[0]))
                    pasos.append(f"x = {ct}: el límite existe y vale {num_texto(lims[0])}, pero f({ct}) no está definida → "
                                 "discontinuidad evitable (un «hueco» en la gráfica).")
        horiz, obl = {}, {}
        if self.periodo is None:
            for nom, lado in (("−∞", -sp.oo), ("+∞", sp.oo)):
                borde = D.sup if lado == sp.oo else D.inf
                if borde != lado:
                    continue
                try:
                    L = self._limite_lado(lado, "")
                except Exception:  # noqa: BLE001
                    continue
                if self._real_finito(L):
                    horiz[nom] = L
                    pasos.append(f"lim x→{nom} f = {num_texto(L)} → asíntota horizontal y = {num_texto(L).split(' ≈')[0]} hacia {nom}.")
                elif L in (sp.oo, -sp.oo):
                    try:
                        m = con_limite(sp.limit, self.f / X, X, lado, segundos=4)
                        if self._real_finito(m) and m != 0:
                            n = con_limite(sp.limit, self.f - m * X, X, lado, segundos=4)
                            if self._real_finito(n):
                                zs = np.linspace(20, 40, 9) * (1 if lado == sp.oo else -1)
                                dif = self.fn(zs) - (float(m) * zs + float(n))
                                if np.all(np.abs(dif[np.isfinite(dif)]) < 1e-9):
                                    pasos.append(f"Hacia {nom}, f coincide con la recta y = {bonito(m * X + n)}: "
                                                 "la gráfica es la propia recta, no una asíntota.")
                                else:
                                    obl[nom] = (m, n)
                                    pasos.append(f"Hacia {nom}: m = lim f(x)/x = {num_texto(m)}, n = lim (f(x) − mx) = "
                                                 f"{num_texto(n)} → asíntota oblicua y = {bonito(m * X + n)}.")
                    except Exception:  # noqa: BLE001
                        pass
        partes = []
        if verticales:
            partes.append("verticales: " + ", ".join("x = " + num_texto(c).split(" ≈")[0] for c in verticales))
        hv: Dict[Any, List[str]] = {}
        for k, v in horiz.items():
            hv.setdefault(v, []).append(k)
        for v, ks in hv.items():
            partes.append(f"horizontal y = {num_texto(v).split(' ≈')[0]}" + ("" if len(ks) == 2 else f" (hacia {ks[0]})"))
        ov: Dict[Any, List[str]] = {}
        for k, mn in obl.items():
            ov.setdefault(mn, []).append(k)
        for (m, n), ks in ov.items():
            partes.append(f"oblicua y = {bonito(m * X + n)}" + ("" if len(ks) == 2 else f" (hacia {ks[0]})"))
        if huecos:
            partes.append("discontinuidad evitable en " + ", ".join(self._punto(c, v) for c, v in huecos))
        if self.periodo is not None and verticales:
            partes[0] += f" (en un período; se repiten cada {num_texto(self.periodo).split(' ≈')[0]})"
        if not pasos:
            pasos.append("Ningún borde finito del dominio da límite infinito y los límites en ±∞ no son finitos "
                         "ni de recta: no hay asíntotas.")
        return Propiedad("asintotas", "Asíntotas y discontinuidades", "; ".join(partes) or "no tiene", pasos, True,
                         {"verticales": [float(sp.N(c)) for c in verticales],
                          "horizontales": [(float(sp.N(v)), ks) for v, ks in hv.items()],
                          "oblicuas": [(float(sp.N(m)), float(sp.N(n)), ks) for (m, n), ks in ov.items()],
                          "huecos": [(float(sp.N(c)), float(sp.N(v))) for c, v in huecos]})

    # ---------- inversa ----------
    def inversa(self) -> Propiedad:
        tramos = self._fusionar(self.monotonia_tramos())
        signos = {s for _, _, s, _ in tramos}
        estricta = (0 not in signos) and len(signos) == 1 and self.periodo is None
        pasos = ["f tiene inversa si es inyectiva (valores distintos de x dan valores distintos de f(x)). "
                 "Una función estrictamente monótona es inyectiva."]
        sols = []
        for g in ([self.f_txt, self.f] if self.f_txt != self.f else [self.f]):
            try:
                sols += [z for z in con_limite(sp.solve, sp.Eq(Y, g), X, segundos=6) if z not in sols]
            except Exception:  # noqa: BLE001
                pass
        reales = [s for s in sols if not s.has(sp.I)]
        sols = reales or sols
        pasos.append(f"Se despeja x en y = {bonito(self.f_txt)}: "
                     + (", ".join("x = " + bonito(s) for s in sols) if sols else "no hay despeje con funciones elementales") + ".")

        def rama_valida(sol, intervalos) -> bool:
            fs = self._numerica(sol, Y)
            probados = 0
            for u, v, _, _ in intervalos:
                cand = [punto_prueba(u, v)]
                if u != -sp.oo and v != sp.oo:
                    lo, hi = float(sp.N(u)), float(sp.N(v))
                    cand += [lo + 0.3 * (hi - lo), lo + 0.7 * (hi - lo)]
                elif u == -sp.oo and v == sp.oo:
                    cand += [-2.3, -0.6, 1.9]                  # probar a ambos lados del origen
                elif v == sp.oo:
                    cand += [float(sp.N(u)) + 0.5, float(sp.N(u)) + 3.1]
                else:
                    cand += [float(sp.N(v)) - 0.5, float(sp.N(v)) - 3.1]
                for t in cand:
                    y0 = self.valor(t)
                    if not math.isfinite(y0):
                        continue
                    xr = fs(np.array([y0]))[0]
                    if not math.isfinite(xr) or abs(xr - t) > 1e-6 * max(1.0, abs(t)):
                        return False
                    probados += 1
            return probados > 0

        R, _ = self.imagen_conjunto()
        datos: Dict[str, Any] = {"global": None, "ramas": []}
        if estricta:
            sol = next((s for s in sols if rama_valida(s, tramos)), None)
            if sol is not None:
                inv = sp.simplify(sol.subs(Y, X))
                pasos.append("f es estrictamente " + ("creciente" if signos == {1} else "decreciente")
                             + " en cada intervalo de su dominio y el despeje es único: f es inyectiva.")
                pasos.append(f"Intercambiando los papeles de x e y: f⁻¹(x) = {bonito(inv)}, con "
                             f"Dom f⁻¹ = Im f = {conjunto_texto(R)} e Im f⁻¹ = Dom f.")
                pasos.append("La gráfica de f⁻¹ es la simétrica de la de f respecto de la recta y = x.")
                datos["global"] = inv
                return Propiedad("inversa", "Función inversa", f"f⁻¹(x) = {bonito(inv)}", pasos, True, datos)
            if len(self.comps()) == 1:
                pasos.append("f es estrictamente monótona, luego inyectiva: tiene inversa, aunque no se puede "
                             "escribir con funciones elementales. Su gráfica es la simétrica respecto de y = x.")
                datos["global"] = "sin_formula"
                return Propiedad("inversa", "Función inversa", "existe (f es inyectiva), sin fórmula elemental",
                                 pasos, False, datos)
            # Varios intervalos de dominio: es inyectiva si las imágenes de los tramos no se solapan.
            try:
                piezas = con_limite(self._piezas_imagen, segundos=15)
                disjuntas = all(con_limite(lambda A=A, B=B: sp.Intersection(A, B).doit(), segundos=4) is sp.S.EmptySet
                                for i, A in enumerate(piezas) for B in piezas[i + 1:])
            except Exception:  # noqa: BLE001
                disjuntas = False
            if disjuntas:
                ramas = []
                for u, v, s, ci in tramos:
                    sol = next((z for z in sols if rama_valida(z, [(u, v, s, ci)])), None)
                    ramas.append((u, v, sol))
                pasos.append("f es estrictamente monótona en cada intervalo de su dominio y las imágenes de esos "
                             "intervalos (" + ", ".join(conjunto_texto(P) for P in piezas) + ") no se solapan: "
                             "f es inyectiva y tiene inversa.")
                for u, v, sol in ramas:
                    if sol is not None:
                        inv = sp.simplify(sol.subs(Y, X))
                        pasos.append(f"Sobre la imagen del tramo {self._iv(u, v)}: f⁻¹(x) = {bonito(inv)}.")
                        datos["ramas"].append(((float(sp.N(u)) if u != -sp.oo else -math.inf,
                                                float(sp.N(v)) if v != sp.oo else math.inf), inv))
                datos["global"] = "por_tramos"
                return Propiedad("inversa", "Función inversa", "existe (f es inyectiva); f⁻¹ se define por tramos",
                                 pasos, all(sol is not None for *_, sol in ramas), datos)
        pasos.append("f no es inyectiva en todo su dominio: hay valores de y que se alcanzan en dos o más x "
                     "(por ejemplo, porque f crece y luego decrece). No tiene inversa global.")
        for u, v, s, ci in tramos:
            if s == 0:
                continue
            sol = next((z for z in sols if rama_valida(z, [(u, v, s, ci)])), None)
            if sol is not None:
                inv = sp.simplify(sol.subs(Y, X))
                pasos.append(f"Restringida a {self._iv(u, v)} ({'creciente' if s > 0 else 'decreciente'}): "
                             f"f⁻¹(x) = {bonito(inv)}.")
                datos["ramas"].append(((float(sp.N(u)) if u != -sp.oo else -math.inf,
                                        float(sp.N(v)) if v != sp.oo else math.inf), inv))
        res = "no tiene inversa global"
        if datos["ramas"]:
            res += f"; sí la tiene restringida a cada tramo monótono ({len(datos['ramas'])})"
        return Propiedad("inversa", "Función inversa", res, pasos, True, datos)

    # ---------- otras herramientas ----------
    def derivada(self) -> Propiedad:
        return Propiedad("derivada", "Derivada", f"f'(x) = {bonito(self.d1)}",
                         [f"f'(x) = {bonito(self.d1)}", f"f''(x) = {bonito(self._sin_delta(self.d2))}"], True,
                         {"d1": self.d1})

    def integral(self) -> Propiedad:
        try:
            F = con_limite(sp.integrate, self.f, X, segundos=8)
            ok = not F.has(sp.Integral)
        except Exception:  # noqa: BLE001
            F, ok = None, False
        if not ok:
            return Propiedad("integral", "Primitiva", "no tiene primitiva elemental (o no se halló a tiempo)",
                             ["Ninguna regla de integración elemental la resuelve."], False, {})
        return Propiedad("integral", "Primitiva", f"∫ f(x) dx = {bonito(F)} + C",
                         [f"Comprobación: d/dx [{bonito(F)}] = {bonito(sp.simplify(sp.diff(F, X)))} = f(x)."], True,
                         {"F": F})

    def limite(self, punto: str, lado: str = "+-") -> Propiedad:
        t = punto.strip().replace("∞", "oo").replace("inf", "oo").replace("−", "-")
        p = sp.oo if t in ("oo", "+oo") else -sp.oo if t == "-oo" else sp.sympify(limpiar_texto(t), locals=LOCAL)
        pt = bonito(p)
        try:
            if p in (sp.oo, -sp.oo):
                L = self._limite_infinito(p)
                return Propiedad("limite", "Límite", f"lim x→{pt} f(x) = {num_texto(L)}", [f"lim x→{pt} f(x) = {num_texto(L)}."],
                                 True, {})
            li = con_limite(sp.limit, self.f, X, p, "-", segundos=6)
            ld = con_limite(sp.limit, self.f, X, p, "+", segundos=6)
            if li == ld:
                return Propiedad("limite", "Límite", f"lim x→{pt} f(x) = {num_texto(li)}",
                                 [f"Por la izquierda: {num_texto(li)}; por la derecha: {num_texto(ld)}; coinciden."], True, {})
            return Propiedad("limite", "Límite", f"no existe: por la izquierda {num_texto(li)}, por la derecha {num_texto(ld)}",
                             ["Los límites laterales son distintos."], True, {})
        except Exception as e:  # noqa: BLE001
            return Propiedad("limite", "Límite", f"no se pudo calcular ({e})", [], False, {})

    # ---------- estudio completo ----------
    ORDEN = ["dominio", "imagen", "ceros", "interceptos", "signo", "paridad", "monotonia",
             "extremos", "concavidad", "asintotas", "inversa"]

    def estudio(self, claves: Optional[List[str]] = None, al_terminar: Optional[Callable] = None) -> Estudio:
        est = Estudio(self.f, f_num=self.fn, d1_num=self.d1n, d2_num=self.d2n)
        for k in (claves or self.ORDEN):
            try:
                est.props[k] = getattr(self, k)()
            except Exception as e:  # noqa: BLE001
                est.props[k] = Propiedad(k, k.capitalize(), f"no se pudo determinar ({type(e).__name__})",
                                         [str(e)], False, {})
            if al_terminar:
                al_terminar(est.props[k])
        return est


def _seguro(e, t, var=X):
    try:
        v = complex(sp.N(e.subs(var, t)))
        return v.real if abs(v.imag) < 1e-12 else float("nan")
    except Exception:  # noqa: BLE001
        return float("nan")


# ----------------------------------------------------------------------------------
# Modelo del estudiante (Bayesian Knowledge Tracing) y niveles de ayuda
# ----------------------------------------------------------------------------------
@dataclass
class EstadoBKT:
    p_L0: float = 0.2   # probabilidad inicial de dominio
    p_T: float = 0.3    # probabilidad de aprender en una oportunidad
    p_S: float = 0.1    # probabilidad de desliz (sabe y falla)
    p_G: float = 0.25   # probabilidad de acierto por azar
    p_Kn: float = 0.2   # probabilidad vigente de dominio

    def actualizar(self, correcto: bool) -> float:
        if correcto:
            num = self.p_Kn * (1 - self.p_S)
            den = num + (1 - self.p_Kn) * self.p_G
        else:
            num = self.p_Kn * self.p_S
            den = num + (1 - self.p_Kn) * (1 - self.p_G)
        post = num / den if den > 0 else self.p_Kn
        self.p_Kn = post + (1 - post) * self.p_T
        return self.p_Kn


NIVELES = {
    "H1": "Recordatorio del concepto",
    "H2": "Descomposición en pasos",
    "H3": "Ejemplo análogo resuelto",
    "H4": "Solución guiada completa",
}


def nivel_ayuda(p: float) -> str:
    if p > 0.8:
        return "H1"
    if p > 0.55:
        return "H2"
    if p > 0.3:
        return "H3"
    return "H4"


RECORDATORIOS = {
    "dominio": "El dominio son los x para los que f(x) existe en ℝ: revisa denominadores, raíces pares y logaritmos.",
    "imagen": "La imagen son los valores y que alcanza f. Piensa en los extremos y en los límites en los bordes del dominio.",
    "ceros": "Los ceros son las soluciones de f(x) = 0 que están en el dominio.",
    "interceptos": "Con el eje Y se evalúa f(0); con el eje X se buscan los ceros.",
    "signo": "Marca ceros y puntos fuera del dominio en la recta y prueba un valor en cada intervalo.",
    "paridad": "Calcula f(−x) y compáralo con f(x) y con −f(x); el dominio debe ser simétrico.",
    "monotonia": "f crece donde f' > 0 y decrece donde f' < 0. Busca primero los puntos críticos.",
    "extremos": "Un extremo relativo aparece donde f' cambia de signo.",
    "concavidad": "Mira el signo de f'': positivo, cóncava hacia arriba; negativo, hacia abajo.",
    "asintotas": "Verticales: límites infinitos en bordes finitos del dominio. Horizontales: límites finitos en ±∞.",
    "inversa": "Hay inversa si f es inyectiva; despeja x en y = f(x) e intercambia los papeles.",
    "derivada": "Aplica las reglas de derivación: suma, producto, cociente y cadena.",
    "integral": "Busca una F con F' = f; comprueba derivando.",
    "limite": "Sustituye; si sale una indeterminación, factoriza, racionaliza o usa límites notables.",
}

EJEMPLOS_ANALOGOS = {
    "dominio": "Ejemplo: g(x) = √(x−3)/(x−5). Raíz: x−3 ≥ 0 → x ≥ 3. Denominador: x ≠ 5. Dom g = [3, 5) ∪ (5, +∞).",
    "imagen": "Ejemplo: g(x) = x² + 1 tiene mínimo 1 en x = 0 y tiende a +∞: Im g = [1, +∞).",
    "ceros": "Ejemplo: g(x) = (x²−9)/(x+3). Numerador: x = ±3; pero −3 no está en el dominio → único cero x = 3.",
    "interceptos": "Ejemplo: g(x) = x² − 4: g(0) = −4 → (0, −4); ceros ±2 → (−2, 0) y (2, 0).",
    "signo": "Ejemplo: g(x) = (x−1)(x+2): ceros −2 y 1; g > 0 en (−∞,−2) ∪ (1,+∞) y g < 0 en (−2,1).",
    "paridad": "Ejemplo: g(x) = x³ − x: g(−x) = −x³ + x = −g(x) → impar.",
    "monotonia": "Ejemplo: g(x) = x² − 2x: g'(x) = 2x − 2 = 0 en x = 1; decrece en (−∞,1) y crece en (1,+∞).",
    "extremos": "Ejemplo: g(x) = x³ − 3x: g' = 3(x²−1); en −1 pasa de + a − (máx.), en 1 de − a + (mín.).",
    "concavidad": "Ejemplo: g(x) = x³: g'' = 6x; cóncava hacia abajo en (−∞,0), hacia arriba en (0,+∞); inflexión en 0.",
    "asintotas": "Ejemplo: g(x) = (2x+1)/(x−1): vertical x = 1; horizontal y = 2.",
    "inversa": "Ejemplo: g(x) = 2x + 3 es creciente; y = 2x + 3 → x = (y−3)/2 → g⁻¹(x) = (x−3)/2.",
}

BANCO_EJERCICIOS = ["x^2 - 4", "(x+1)/(x-2)", "sqrt(x-1)", "x^3 - 3x", "ln(x+2)", "e^x - 1",
                    "x/(x^2+1)", "abs(x) - 2", "(x^2-1)/(x-1)", "1/x^2", "2x + 3", "x^4 - 2x^2",
                    "sqrt(4 - x^2)", "(2x-1)/(x+3)", "x e^(-x)", "x^3"]
