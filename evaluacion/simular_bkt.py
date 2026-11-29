"""Verificación por simulación del modelo del estudiante (BKT) y de la política de ayuda de FunciAI.

Uso:   python simular_bkt.py

Se generan estudiantes sintéticos con el proceso generativo de Bayesian Knowledge Tracing
(Corbett y Anderson, 1995). Para cada estudiante y cada concepto, los parámetros «verdaderos»
(L0, T, S, G) se sortean alrededor de los valores por defecto de FunciAI, de modo que el modelo
estima con parámetros deliberadamente mal especificados, como ocurre en un aula real.

Se mide:
  1. Capacidad predictiva: AUC de la probabilidad de acierto que predice el modelo antes de
     cada respuesta, y error de calibración.
  2. Fidelidad del estado: exactitud al clasificar «domina / no domina» frente al estado oculto.
  3. Política de ayuda: distribución del nivel con que FunciAI abre cada pregunta (H1–H3; la
     solución completa H4 solo llega por escalamiento tras errores o a petición).

No mide aprendizaje real: verifica que el modelo y la política se comportan como se diseñaron.
Salidas en evaluacion/resultados/ (CSV, JSON y figuras PNG a 300 ppp).
"""
from __future__ import annotations

import csv
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from funciai_motor import EstadoBKT, nivel_ayuda  # noqa: E402

SALIDA = os.path.join(AQUI, "resultados")
N_EST = 2000          # secuencias estudiante-concepto simuladas
N_OPS = 12            # oportunidades de práctica por secuencia
SEMILLA = 2026
DEF = EstadoBKT()     # parámetros que usa FunciAI


def sortear_parametros(rng):
    """Parámetros verdaderos de un estudiante: ±50 % alrededor de los de FunciAI, acotados."""
    f = lambda v, lo, hi: float(np.clip(v * rng.uniform(0.5, 1.5), lo, hi))  # noqa: E731
    return f(DEF.p_L0, 0.01, 0.9), f(DEF.p_T, 0.02, 0.8), f(DEF.p_S, 0.01, 0.3), f(DEF.p_G, 0.01, 0.4)


def auc(y, p):
    """Área bajo la curva ROC (Mann-Whitney), sin dependencias externas."""
    y, p = np.asarray(y), np.asarray(p)
    orden = np.argsort(p)
    rangos = np.empty(len(p))
    rangos[orden] = np.arange(1, len(p) + 1)
    # rangos promedio en empates
    for v in np.unique(p):
        m = p == v
        if m.sum() > 1:
            rangos[m] = rangos[m].mean()
    n1, n0 = y.sum(), len(y) - y.sum()
    return float((rangos[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main():
    os.makedirs(SALIDA, exist_ok=True)
    rng = np.random.default_rng(SEMILLA)
    y_all, p_all = [], []
    acierto_estado = np.zeros(N_OPS)
    p_media = np.zeros(N_OPS)
    real_media = np.zeros(N_OPS)
    niveles = np.zeros((N_OPS, 4))
    oport_dominio = []
    for _ in range(N_EST):
        L0, T, S, G = sortear_parametros(rng)
        sabe = rng.random() < L0
        est = EstadoBKT()
        alcanzado = None
        for t in range(N_OPS):
            h = nivel_ayuda(est.p_Kn)
            if h == "H4":      # como en el tutor: el primer intento abre, como máximo, con un ejemplo (H3)
                h = "H3"
            niveles[t, "H1 H2 H3 H4".split().index(h)] += 1
            p_pred = est.p_Kn * (1 - est.p_S) + (1 - est.p_Kn) * est.p_G
            correcto = (rng.random() < (1 - S)) if sabe else (rng.random() < G)
            y_all.append(int(correcto))
            p_all.append(p_pred)
            acierto_estado[t] += int((est.p_Kn >= 0.5) == sabe)
            p_media[t] += est.p_Kn
            real_media[t] += sabe
            est.actualizar(bool(correcto))
            if alcanzado is None and est.p_Kn >= 0.95:
                alcanzado = t + 1
            if not sabe and rng.random() < T:
                sabe = True
        oport_dominio.append(alcanzado if alcanzado is not None else np.nan)

    y_all, p_all = np.array(y_all), np.array(p_all)
    A = auc(y_all, p_all)
    # calibración: 10 deciles de probabilidad predicha
    bins = np.quantile(p_all, np.linspace(0, 1, 11))
    idx = np.clip(np.digitize(p_all, bins[1:-1]), 0, 9)
    ece = sum(abs(y_all[idx == b].mean() - p_all[idx == b].mean()) * (idx == b).mean() for b in range(10) if (idx == b).any())
    rmse = float(np.sqrt(np.mean((y_all - p_all) ** 2)))
    od = np.array(oport_dominio)
    resumen = {
        "secuencias": N_EST, "oportunidades": N_OPS, "respuestas": int(y_all.size), "semilla": SEMILLA,
        "AUC": round(A, 3), "RMSE": round(rmse, 3), "ECE": round(float(ece), 3),
        "exactitud_estado_por_oportunidad": [round(v / N_EST, 3) for v in acierto_estado],
        "exactitud_estado_media": round(float(acierto_estado.sum() / (N_EST * N_OPS)), 3),
        "secuencias_que_alcanzan_0.95_%": round(float(100 * np.mean(~np.isnan(od))), 1),
        "oportunidades_hasta_0.95_mediana": float(np.nanmedian(od)),
        "parametros_FunciAI": {"L0": DEF.p_L0, "T": DEF.p_T, "S": DEF.p_S, "G": DEF.p_G},
    }
    with open(os.path.join(SALIDA, "simulacion_bkt.json"), "w", encoding="utf-8") as fh:
        json.dump(resumen, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(SALIDA, "simulacion_bkt_por_oportunidad.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["oportunidad", "p_dominio_estimada_media", "proporcion_que_domina_real", "exactitud_estado",
                    "H1_%", "H2_%", "H3_%", "H4_%"])
        for t in range(N_OPS):
            w.writerow([t + 1, f"{p_media[t] / N_EST:.3f}", f"{real_media[t] / N_EST:.3f}",
                        f"{acierto_estado[t] / N_EST:.3f}"] + [f"{100 * v / N_EST:.1f}" for v in niveles[t]])

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tinta, tinta2, rej = "#0b0b0b", "#52514e", "#e6e5e0"
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": tinta2, "xtick.color": tinta2, "ytick.color": tinta2})
    x = np.arange(1, N_OPS + 1)

    fig, ax = plt.subplots(figsize=(6.5, 3.0), dpi=300)
    ax.plot(x, real_media / N_EST, color="#eb6834", lw=2, marker="o", ms=4, label="Estudiantes que dominan (real)")
    ax.plot(x, p_media / N_EST, color="#2a78d6", lw=2, marker="s", ms=4, label="Dominio estimado por FunciAI (media)")
    ax.set_xlabel("Oportunidad de práctica")
    ax.set_ylabel("Proporción")
    ax.set_ylim(0, 1)
    ax.set_xticks(x)
    ax.grid(color=rej, lw=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(SALIDA, "fig_bkt_estimado_vs_real.png"))
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 2.8), dpi=300)
    cols = ["#86b6ef", "#2a78d6", "#104281"]   # rampa secuencial: más oscuro = más ayuda
    abajo = np.zeros(N_OPS)
    for j, nom in enumerate(["H1 recordatorio", "H2 pasos", "H3 ejemplo análogo"]):
        v = 100 * niveles[:, j] / N_EST
        ax.bar(x, v, bottom=abajo, color=cols[j], label=nom, width=0.75, edgecolor="white", linewidth=1)
        abajo += v
    ax.set_xlabel("Oportunidad de práctica")
    ax.set_ylabel("Secuencias (%)")
    ax.set_xticks(x)
    ax.set_ylim(0, 100)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.15), fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(SALIDA, "fig_niveles_ayuda.png"))
    plt.close(fig)
    print(json.dumps(resumen, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
