"""Análisis de la validación de FunciAI por juicio de expertos.

Uso:   python analizar_expertos.py        (lee respuestas_jueces.csv de esta carpeta)

- V de Aiken por ítem y por dimensión (escala 1–4) con IC 95 % de Penfield y Giacobbi (2004).
  Criterio: V ≥ 0,70 y límite inferior > 0,50.
- Acuerdo: proporción de valoraciones ≥ 3 y W de Kendall con corrección por empates.
- SUS (Brooke, 1996) por juez, media y desviación estándar.
Salidas: tabla_aiken_items.csv, tabla_aiken_dimensiones.csv, sus_por_juez.csv, resumen_expertos.json,
fig_aiken_items.png.
"""
import csv, json, math, os
import numpy as np
from scipy import stats

AQUI = os.path.dirname(os.path.abspath(__file__))
ITEMS = ["Resultados correctos", "Pasos rigurosos", "Notación habitual", "Exacto vs. numérico",
         "Pistas progresivas", "Retroalimentación orientadora", "Respuestas equivalentes", "Ayuda adaptativa",
         "Lenguaje claro", "Gráfica útil", "Contenidos del programa", "Útil en clase y estudio autónomo",
         "Lo usaría con estudiantes", "Entrada sencilla", "Tiempo de respuesta", "Sin errores"]
DIMS = {"Corrección matemática": range(1, 5), "Pertinencia pedagógica": range(5, 9), "Claridad": range(9, 11),
        "Adecuación curricular": range(11, 14), "Funcionalidad": range(14, 17), "Global": range(1, 17)}


def aiken(xs, c=4, z=1.96):
    xs = list(xs); n, k = len(xs), c - 1
    V = sum(x - 1 for x in xs) / (n * k)
    a = 2 * n * k * V + z * z; b = z * math.sqrt(4 * n * k * V * (1 - V) + z * z); d = 2 * (n * k + z * z)
    return V, (a - b) / d, (a + b) / d


def sus(r):
    return 2.5 * sum((r[f"S{i}"] - 1) if i % 2 else (5 - r[f"S{i}"]) for i in range(1, 11))


def main():
    filas = list(csv.DictReader(open(os.path.join(AQUI, "respuestas_jueces.csv"), encoding="utf-8")))
    for f in filas:
        for k in f:
            if k != "juez":
                f[k] = int(f[k])
    M = np.array([[f[f"R{i}"] for i in range(1, 17)] for f in filas])
    n = len(filas)
    items = []
    with open(os.path.join(AQUI, "tabla_aiken_items.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["item", "afirmacion", "media", "V", "IC95_inf", "IC95_sup", "validado"])
        for i in range(16):
            V, L, U = aiken(M[:, i]); ok = V >= 0.70 and L > 0.50
            items.append((i + 1, V, L, U, ok))
            w.writerow([i + 1, ITEMS[i], f"{M[:, i].mean():.2f}", f"{V:.2f}", f"{L:.2f}", f"{U:.2f}", "sí" if ok else "no"])
    dims = {}
    with open(os.path.join(AQUI, "tabla_aiken_dimensiones.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["dimension", "items", "V", "IC95_inf", "IC95_sup", "valoraciones_>=3_%"])
        for nm, r in DIMS.items():
            xs = M[:, [i - 1 for i in r]].ravel(); V, L, U = aiken(xs)
            dims[nm] = (V, L, U)
            w.writerow([nm, f"{r.start}-{r.stop - 1}", f"{V:.2f}", f"{L:.2f}", f"{U:.2f}", f"{100 * np.mean(xs >= 3):.1f}"])
    m, k = M.shape
    R = np.array([stats.rankdata(row) for row in M]); Rj = R.sum(0); S = ((Rj - Rj.mean()) ** 2).sum()
    T = sum(((c ** 3) - c).sum() for c in (np.unique(row, return_counts=True)[1] for row in M))
    W = 12 * S / (m * m * (k ** 3 - k) - m * T); chi = m * (k - 1) * W; p = float(1 - stats.chi2.cdf(chi, k - 1))
    sc = [sus(f) for f in filas]
    with open(os.path.join(AQUI, "sus_por_juez.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["juez", "SUS"]); [w.writerow([f["juez"], f"{s:.1f}"]) for f, s in zip(filas, sc)]
    res = {"jueces": n, "items_validados": int(sum(it[4] for it in items)),
           "dimensiones": {k2: [round(x, 3) for x in v] for k2, v in dims.items()},
           "valoraciones_>=3_%": round(float(100 * np.mean(M >= 3)), 1),
           "valoraciones_4_%": round(float(100 * np.mean(M == 4)), 1),
           "kendall_W": round(float(W), 3), "chi2": round(float(chi), 2), "gl": k - 1, "p": round(p, 3),
           "SUS": [round(s, 1) for s in sc], "SUS_media": round(float(np.mean(sc)), 1),
           "SUS_DE": round(float(np.std(sc, ddof=1)), 1), "SUS_min": min(sc), "SUS_max": max(sc)}
    json.dump(res, open(os.path.join(AQUI, "resumen_expertos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # Figura: V de Aiken por ítem con IC 95 %, agrupada por dimensión
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; import matplotlib.ticker
    plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e"})
    fig, ax = plt.subplots(figsize=(6.5, 4.6), dpi=300)
    y = np.arange(16)[::-1]
    V = np.array([it[1] for it in items]); L = np.array([it[2] for it in items]); U = np.array([it[3] for it in items])
    ax.axvspan(0, 0.50, color="#f0efec", zorder=0)
    ax.axvline(0.70, color="#898781", lw=1, ls="--", zorder=1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}".replace(".", ",")))
    ax.errorbar(V, y, xerr=[V - L, U - V], fmt="o", color="#2a78d6", ecolor="#52514e", elinewidth=1, capsize=2, ms=5, zorder=3)
    ax.set_yticks(y, [f"{i + 1}. {t}" for i, t in enumerate(ITEMS)])
    ax.set_xlim(0.3, 1.02); ax.set_xlabel("V de Aiken (IC 95 %)")
    ax.text(0.705, 15.6, "V ≥ 0,70", fontsize=7.5, color="#52514e")
    ax.text(0.31, 15.6, "zona IC < 0,50", fontsize=7.5, color="#52514e")
    for b in (3.5, 7.5, 9.5, 12.5):
        ax.axhline(15 - b + 0.0, color="#e6e5e0", lw=0.8, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(AQUI, "fig_aiken_items.png")); plt.close(fig)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    for it in items: print(it)


if __name__ == "__main__":
    main()
