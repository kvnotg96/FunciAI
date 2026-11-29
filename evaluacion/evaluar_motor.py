"""Validación técnica de FunciAI frente a respuestas de referencia y frente a SymPy directo.

Uso:   python evaluar_motor.py            (desde la carpeta evaluacion/)

Para cada función del banco se comparan siete propiedades con la referencia escrita a mano:
dominio, imagen, ceros, paridad, extremos relativos, asíntotas e inyectividad. Se evalúan dos
sistemas en las mismas condiciones (un proceso por función, límite de 60 s):

  * FunciAI: el motor completo (simbólico con respaldo numérico y reglas del aula).
  * SymPy directo: la llamada estándar de un sistema de álgebra computacional para cada
    propiedad, sin el procesamiento de FunciAI (línea base).

Salidas en evaluacion/resultados/: detalle por función (CSV), tabla por propiedad con IC 95 %
de Wilson (CSV), tabla por categoría (CSV), tiempos (CSV), resumen (JSON) y figuras (PNG, 300 ppp).
"""
from __future__ import annotations

import csv
import json
import math
import multiprocessing as mp
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)

from banco_funciones import CATEGORIAS  # noqa: E402

# python evaluar_motor.py          -> banco de desarrollo (65 funciones), salida en resultados/
# python evaluar_motor.py prueba   -> conjunto de prueba independiente (25), salida en resultados_prueba/
PRUEBA = len(sys.argv) > 1 and sys.argv[1] == "prueba"
if PRUEBA:
    from banco_prueba import BANCO  # noqa: E402
else:
    from banco_funciones import BANCO  # noqa: E402

PROPIEDADES = ["dominio", "imagen", "ceros", "paridad", "extremos", "asintotas", "inversa"]
NOMBRE_PROP = {"dominio": "Dominio", "imagen": "Imagen", "ceros": "Ceros", "paridad": "Paridad",
               "extremos": "Extremos", "asintotas": "Asíntotas", "inversa": "Inyectividad"}
LIMITE_S = 60
SALIDA = os.path.join(AQUI, "resultados_prueba" if PRUEBA else "resultados")


# ------------------------------------------------------------------------------------------
# Utilidades de comparación
# ------------------------------------------------------------------------------------------
def conjunto_ref(txt):
    import sympy as sp
    from funciai_tutor import leer_conjunto
    t = txt.replace(" ", "")
    if t.startswith("{"):
        return sp.FiniteSet(*[sp.sympify(v) for v in t.strip("{}").split(",")])
    return leer_conjunto(txt)


def conjuntos_ok(ref_txt, S) -> bool:
    import sympy as sp
    from funciai_tutor import conjuntos_iguales
    if S is None or not isinstance(S, sp.Set):
        return False
    R = conjunto_ref(ref_txt)
    if isinstance(R, sp.FiniteSet) or isinstance(S, sp.FiniteSet):
        try:
            return isinstance(S, sp.FiniteSet) and isinstance(R, sp.FiniteSet) and \
                lista_ok([float(v) for v in R], [float(sp.N(v)) for v in S])
        except Exception:  # noqa: BLE001
            return False
    try:
        return conjuntos_iguales(R, S)
    except Exception:  # noqa: BLE001
        return False


def lista_ok(ref, obt, tol=1e-4) -> bool:
    if obt is None:
        return False
    a, b = sorted(ref), sorted(obt)
    return len(a) == len(b) and all(abs(x - y) <= tol * max(1, abs(x)) for x, y in zip(a, b))


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def fila_ref(fila):
    cat, f, dom, img, ceros, par, mx, mn, av, ah, iny = fila
    return {"cat": cat, "f": f, "dominio": dom, "imagen": img, "ceros": ceros, "paridad": par,
            "max": mx, "min": mn, "av": av, "ah": ah, "inversa": iny}


def comparar(ref, obt):
    """obt: dict con las respuestas de un sistema (o None si falló). Devuelve {prop: bool}."""
    res = {}
    if ref["dominio"] is not None:
        res["dominio"] = obt is not None and conjuntos_ok(ref["dominio"], obt.get("dominio"))
    if ref["imagen"] is not None:
        res["imagen"] = obt is not None and conjuntos_ok(ref["imagen"], obt.get("imagen"))
    if ref["ceros"] is not None:
        res["ceros"] = obt is not None and lista_ok(ref["ceros"], obt.get("ceros"))
    res["paridad"] = obt is not None and obt.get("paridad") == ref["paridad"]
    if ref["max"] is not None:
        res["extremos"] = obt is not None and lista_ok(ref["max"], obt.get("max")) and lista_ok(ref["min"], obt.get("min"))
    res["asintotas"] = obt is not None and lista_ok(ref["av"], obt.get("av")) and lista_ok(ref["ah"], obt.get("ah"))
    res["inversa"] = obt is not None and obt.get("inversa") is not None and obt.get("inversa") == ref["inversa"]
    return res


# ------------------------------------------------------------------------------------------
# Sistema 1: FunciAI
# ------------------------------------------------------------------------------------------
def correr_funciai(f, q):
    import sympy as sp
    from funciai_motor import MotorFunciones, leer_funcion
    t0 = time.perf_counter()
    m = MotorFunciones(leer_funcion(f))
    est = m.estudio()
    dt = time.perf_counter() - t0
    P = est.props
    A = P["asintotas"].datos
    q.put({"dominio": P["dominio"].datos.get("conjunto"), "imagen": P["imagen"].datos.get("conjunto"),
           "ceros": P["ceros"].datos.get("ceros"), "paridad": P["paridad"].datos.get("tipo"),
           "max": [c for c, _ in P["extremos"].datos.get("max", [])],
           "min": [c for c, _ in P["extremos"].datos.get("min", [])],
           "av": A.get("verticales", []), "ah": [h for h, _ in A.get("horizontales", [])],
           "inversa": P["inversa"].datos.get("global") is not None,
           "exactas": {k: P[k].exacto for k in P}, "t": dt})


# ------------------------------------------------------------------------------------------
# Sistema 2: SymPy directo (línea base)
# ------------------------------------------------------------------------------------------
def correr_sympy(f, q):
    import sympy as sp
    from sympy.calculus.util import continuous_domain, function_range
    from funciai_motor import X, con_limite, leer_funcion
    t0 = time.perf_counter()
    expr = leer_funcion(f)
    out = {}

    def intento(fn, *a, s=10, **k):
        try:
            return con_limite(fn, *a, segundos=s, **k)
        except Exception:  # noqa: BLE001
            return None

    D = intento(continuous_domain, expr, X, sp.S.Reals)
    out["dominio"] = D
    Dw = D if D is not None else sp.S.Reals
    out["imagen"] = intento(function_range, expr, X, Dw)
    T = intento(sp.periodicity, expr, X)

    def puntos(S):
        if S is None or isinstance(S, sp.ConditionSet):
            return None
        if T is not None and T != 0:
            S = intento(lambda: sp.Intersection(S, sp.Interval(0, T)).doit())
        if isinstance(S, sp.FiniteSet):
            return [float(sp.N(v)) for v in S if v.is_real is not False]
        if S is sp.S.EmptySet:
            return []
        return None

    out["ceros"] = puntos(intento(sp.solveset, expr, X, Dw))
    menos = expr.subs(X, -X)
    par = intento(sp.simplify, menos - expr)
    imp = intento(sp.simplify, menos + expr)
    out["paridad"] = "par" if par == 0 else "impar" if imp == 0 else "ninguna"
    d1, d2 = sp.diff(expr, X), sp.diff(expr, X, 2)
    crit = puntos(intento(sp.solveset, d1, X, Dw))
    out["max"], out["min"] = (None, None) if crit is None else ([], [])
    for c in crit or []:
        v = intento(lambda: float(sp.N(d2.subs(X, c))))
        if v is not None and math.isfinite(v):
            if v < 0:
                out["max"].append(c)
            elif v > 0:
                out["min"].append(c)
    av = []
    sing = intento(sp.singularities, expr, X)
    if isinstance(sing, sp.FiniteSet):
        for c in sing:
            if c.is_real:
                L = [intento(sp.limit, expr, X, c, lado) for lado in ("-", "+")]
                if any(l in (sp.oo, -sp.oo, sp.zoo) for l in L):
                    av.append(float(c))
    out["av"] = av
    ah = []
    for lado in (sp.oo, -sp.oo):
        L = intento(sp.limit, expr, X, lado)
        try:
            v = float(L) if (L is not None and L.is_real and L.is_finite) else None
        except TypeError:
            v = None
        if v is not None and all(abs(v - w) > 1e-9 for w in ah):
            ah.append(v)
    out["ah"] = ah
    Y = sp.Symbol("y", real=True)
    sols = intento(sp.solve, sp.Eq(Y, expr), X)
    out["inversa"] = None if sols is None else (len([s for s in sols if not s.has(sp.I)]) == 1)
    out["t"] = time.perf_counter() - t0
    q.put(out)


def en_proceso(fn, f):
    q = mp.Queue()
    p = mp.Process(target=fn, args=(f, q), daemon=True)
    t0 = time.perf_counter()
    p.start()
    try:
        res = q.get(timeout=LIMITE_S)
    except Exception:  # noqa: BLE001
        res = None
    p.join(1)
    if p.is_alive():
        p.terminate()
    if res is None:
        res = None
    return res, time.perf_counter() - t0


# ------------------------------------------------------------------------------------------
# Figuras
# ------------------------------------------------------------------------------------------
AZUL, NARANJA, TINTA, TINTA2, REJILLA = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e6e5e0"


def figuras(tabla, tiempos_f, tiempos_s, exact_rate):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": TINTA2, "axes.labelcolor": TINTA,
                         "xtick.color": TINTA2, "ytick.color": TINTA2, "font.family": "DejaVu Sans"})

    # Figura 1: exactitud por propiedad, FunciAI vs SymPy directo, con IC 95 %
    fig, ax = plt.subplots(figsize=(6.5, 3.4), dpi=300)
    x = np.arange(len(PROPIEDADES))
    w = 0.38
    for i, (sis, col, nom) in enumerate((("funciai", AZUL, "FunciAI"), ("sympy", NARANJA, "SymPy directo"))):
        p = [tabla[k][sis]["p"] * 100 for k in PROPIEDADES]
        lo = [max(0.0, p[j] - tabla[k][sis]["ic"][0] * 100) for j, k in enumerate(PROPIEDADES)]
        hi = [max(0.0, tabla[k][sis]["ic"][1] * 100 - p[j]) for j, k in enumerate(PROPIEDADES)]
        pos = x + (i - 0.5) * (w + 0.02)
        ax.bar(pos, p, w, color=col, label=nom, zorder=3)
        ax.errorbar(pos, p, yerr=[lo, hi], fmt="none", ecolor=TINTA2, elinewidth=1, capsize=2, zorder=4)
        for xx, v in zip(pos, p):
            ax.text(xx, 2, f"{v:.0f}", ha="center", va="bottom", fontsize=7, color="white", zorder=5)
    ax.set_xticks(x, [NOMBRE_PROP[k] for k in PROPIEDADES])
    ax.set_ylabel("Respuestas correctas (%)")
    ax.set_ylim(0, 105)
    ax.grid(axis="y", color=REJILLA, lw=0.8, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.13), ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(SALIDA, "fig_exactitud_propiedades.png"))
    plt.close(fig)

    # Figura 2: tiempo de estudio completo por función (escala logarítmica)
    fig, ax = plt.subplots(figsize=(6.5, 2.6), dpi=300)
    datos = [np.array(tiempos_f), np.array(tiempos_s)]
    rng = np.random.default_rng(3)
    for i, (d, col) in enumerate(zip(datos, (AZUL, NARANJA))):
        ax.boxplot([d], positions=[i], vert=False, widths=0.5, showfliers=False,
                   medianprops=dict(color=TINTA, lw=1.5), boxprops=dict(color=TINTA2),
                   whiskerprops=dict(color=TINTA2), capprops=dict(color=TINTA2))
        ax.scatter(d, i + rng.uniform(-0.15, 0.15, d.size), s=10, color=col, alpha=0.8, zorder=3,
                   edgecolors="white", linewidths=0.4)
    ax.set_yticks([0, 1], ["FunciAI\n(11 propiedades)", "SymPy directo\n(7 propiedades)"])
    ax.set_xscale("log")
    ax.set_xlabel("Tiempo por función (s, escala logarítmica)")
    ax.grid(axis="x", color=REJILLA, lw=0.8, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(SALIDA, "fig_tiempos.png"))
    plt.close(fig)

    # Figura 3: proporción de resultados exactos (simbólicos) por propiedad en FunciAI
    claves = list(exact_rate.keys())
    fig, ax = plt.subplots(figsize=(6.5, 2.8), dpi=300)
    v = [exact_rate[k] * 100 for k in claves]
    ax.barh(range(len(claves)), v, color=AZUL, height=0.6, zorder=3)
    ax.barh(range(len(claves)), [100 - z for z in v], left=v, color="#cde2fb", height=0.6, zorder=3)
    for i, z in enumerate(v):
        ax.text(z - 1, i, f"{z:.0f} %", ha="right", va="center", color="white", fontsize=7, zorder=4)
    ax.set_yticks(range(len(claves)), claves)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Resultados (%) — oscuro: exacto simbólico; claro: con apoyo numérico")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(SALIDA, "fig_exacto_vs_numerico.png"))
    plt.close(fig)


# ------------------------------------------------------------------------------------------
def main():
    os.makedirs(SALIDA, exist_ok=True)
    detalle, tiempos_f, tiempos_s = [], [], []
    acum = {k: {"funciai": [0, 0], "sympy": [0, 0]} for k in PROPIEDADES}
    por_cat = {}
    exactas = {}
    for n, fila in enumerate(BANCO, 1):
        ref = fila_ref(fila)
        rf, tf = en_proceso(correr_funciai, ref["f"])
        rs, ts = en_proceso(correr_sympy, ref["f"])
        cf, cs = comparar(ref, rf), comparar(ref, rs)
        tiempos_f.append(rf["t"] if rf else tf)
        tiempos_s.append(rs["t"] if rs else ts)
        if rf:
            for k, ex in rf["exactas"].items():
                exactas.setdefault(k, [0, 0])
                exactas[k][0] += int(ex)
                exactas[k][1] += 1
        for k in cf:
            acum[k]["funciai"][0] += int(cf[k]); acum[k]["funciai"][1] += 1
            acum[k]["sympy"][0] += int(cs[k]); acum[k]["sympy"][1] += 1
            pc = por_cat.setdefault(ref["cat"], {"funciai": [0, 0], "sympy": [0, 0], "funciones": set()})
            pc["funciones"].add(ref["f"])
            pc["funciai"][0] += int(cf[k]); pc["funciai"][1] += 1
            pc["sympy"][0] += int(cs[k]); pc["sympy"][1] += 1
        fallos_f = [k for k, v in cf.items() if not v]
        fallos_s = [k for k, v in cs.items() if not v]
        detalle.append([n, CATEGORIAS[ref["cat"]], ref["f"], f"{tiempos_f[-1]:.3f}", f"{tiempos_s[-1]:.3f}",
                        sum(cf.values()), len(cf), sum(cs.values()), len(cs), "; ".join(fallos_f), "; ".join(fallos_s)])
        print(f"{n:2d} {ref['f']:22s} FunciAI {sum(cf.values())}/{len(cf)} ({tiempos_f[-1]:5.2f}s) "
              f"SymPy {sum(cs.values())}/{len(cs)} ({tiempos_s[-1]:5.2f}s)  fallos FunciAI: {fallos_f}")

    with open(os.path.join(SALIDA, "detalle_por_funcion.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["n", "categoria", "funcion", "t_funciai_s", "t_sympy_s", "aciertos_funciai", "contrastes",
                    "aciertos_sympy", "contrastes_sympy", "fallos_funciai", "fallos_sympy"])
        w.writerows(detalle)

    tabla = {}
    with open(os.path.join(SALIDA, "tabla_por_propiedad.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["propiedad", "n", "funciai_aciertos", "funciai_%", "funciai_IC95_inf", "funciai_IC95_sup",
                    "sympy_aciertos", "sympy_%", "sympy_IC95_inf", "sympy_IC95_sup"])
        for k in PROPIEDADES:
            tabla[k] = {}
            fila = [NOMBRE_PROP[k], acum[k]["funciai"][1]]
            for sis in ("funciai", "sympy"):
                a, nn = acum[k][sis]
                ic = wilson(a, nn)
                tabla[k][sis] = {"k": a, "n": nn, "p": a / nn, "ic": ic}
                fila += [a, f"{100 * a / nn:.1f}", f"{100 * ic[0]:.1f}", f"{100 * ic[1]:.1f}"]
            w.writerow(fila)
        tot = {s: [sum(acum[k][s][0] for k in PROPIEDADES), sum(acum[k][s][1] for k in PROPIEDADES)]
               for s in ("funciai", "sympy")}
        fila = ["Global", tot["funciai"][1]]
        for s in ("funciai", "sympy"):
            a, nn = tot[s]
            ic = wilson(a, nn)
            fila += [a, f"{100 * a / nn:.1f}", f"{100 * ic[0]:.1f}", f"{100 * ic[1]:.1f}"]
        w.writerow(fila)

    with open(os.path.join(SALIDA, "tabla_por_categoria.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["categoria", "funciones", "contrastes", "funciai_%", "sympy_%"])
        for c, d in por_cat.items():
            w.writerow([CATEGORIAS[c], len(d["funciones"]), d["funciai"][1],
                        f"{100 * d['funciai'][0] / d['funciai'][1]:.1f}", f"{100 * d['sympy'][0] / d['sympy'][1]:.1f}"])

    import numpy as np
    tf, tsy = np.array(tiempos_f), np.array(tiempos_s)
    with open(os.path.join(SALIDA, "tiempos.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["sistema", "mediana_s", "Q1_s", "Q3_s", "P90_s", "max_s", "funciones_<1s_%"])
        for nom, t in (("FunciAI", tf), ("SymPy directo", tsy)):
            w.writerow([nom, f"{np.median(t):.2f}", f"{np.percentile(t, 25):.2f}", f"{np.percentile(t, 75):.2f}",
                        f"{np.percentile(t, 90):.2f}", f"{t.max():.2f}", f"{100 * np.mean(t < 1):.1f}"])

    nombres_ex = {"dominio": "Dominio", "imagen": "Imagen", "ceros": "Ceros", "interceptos": "Interceptos",
                  "signo": "Signo", "paridad": "Paridad", "monotonia": "Monotonía", "extremos": "Extremos",
                  "concavidad": "Concavidad", "asintotas": "Asíntotas", "inversa": "Inversa"}
    exact_rate = {nombres_ex.get(k, k): a / nn for k, (a, nn) in exactas.items()}
    figuras(tabla, tiempos_f, tiempos_s, exact_rate)

    resumen = {"funciones": len(BANCO), "tabla": tabla, "global": tot,
               "exactas_total": [sum(a for a, _ in exactas.values()), sum(n for _, n in exactas.values())],
               "tiempo_mediana_funciai": float(np.median(tf)), "tiempo_max_funciai": float(tf.max()),
               "version_python": sys.version.split()[0]}
    import sympy, numpy, scipy
    resumen["versiones"] = {"sympy": sympy.__version__, "numpy": numpy.__version__, "scipy": scipy.__version__}
    with open(os.path.join(SALIDA, "resumen.json"), "w", encoding="utf-8") as fh:
        json.dump(resumen, fh, ensure_ascii=False, indent=1, default=str)
    print("\nGlobal FunciAI %d/%d, SymPy directo %d/%d" % (*tot["funciai"], *tot["sympy"]))
    print("Resultados en", SALIDA)


if __name__ == "__main__":
    mp.set_start_method("spawn", force=True)
    main()
