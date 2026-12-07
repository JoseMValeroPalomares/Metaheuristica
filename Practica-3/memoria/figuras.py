"""Genera las figuras de la memoria (PNG) a partir de estadisticas.json."""

import json
import math
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pypdf import PdfReader

AQUI = Path(__file__).resolve().parent
FIG = AQUI / "figuras"
FIG.mkdir(exist_ok=True)
E = json.loads((AQUI / "estadisticas.json").read_text(encoding="utf-8"))
R = E["resumen"]
INST = ["ch130", "pr144", "a280", "u1060"]
INST_LBL = ["CH130", "PR144", "A280", "U1060"]

# Paleta categórica de referencia (orden fijo) y tintas
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": AXIS,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 200, "savefig.bbox": "tight",
})


def barras(series, titulo, fichero, log=False, ylabel="Desviación media sobre el óptimo (%)"):
    """series: lista de (etiqueta, [valor por instancia])."""
    fig, ax = plt.subplots(figsize=(6.6, 3.2))
    k = len(series)
    ancho = 0.8 / k
    x = np.arange(len(INST))
    for j, (lbl, vals) in enumerate(series):
        ax.bar(x + (j - (k - 1) / 2) * ancho, vals, ancho * 0.92, color=C[j], label=lbl,
               edgecolor="white", linewidth=0.6)
    ax.set_xticks(x, INST_LBL)
    ax.set_ylabel(ylabel)
    if log:
        ax.set_yscale("log")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=min(k, 3), loc="upper center", bbox_to_anchor=(0.5, -0.1), fontsize=8)
    ax.set_title(titulo, loc="left", color=INK, fontsize=10)
    fig.savefig(FIG / fichero)
    plt.close(fig)


def dm(clave):
    return [R[clave][i]["desv_media"] for i in INST]


# Fig 1: SCH
barras([("α=1, β=1", dm("SCH|a1b1")), ("α=2, β=1", dm("SCH|a2b1")), ("α=1, β=2", dm("SCH|a1b2"))],
       "SCH: desviación media por configuración", "f1_sch.png")

# Fig 2: SHMP (log)
barras([(f"α={a}, β={b}, reinic. {'sí' if r == 'RT' else 'no'}", dm(f"SHMP|a{a}b{b}_{r}"))
        for a, b in [(1, 1), (2, 1), (1, 2)] for r in ["RT", "RF"]],
       "SHMP: desviación media por configuración (escala logarítmica)", "f2_shmp.png", log=True)

# Fig 3: SHMM heatmap
cfgs = E["fase_SHMM"]["nombres"]
orden = sorted(cfgs, key=lambda c: E["fase_SHMM"]["rango_medio"][cfgs.index(c)])
M = np.array([dm(f"SHMM|{c}") for c in orden])


def etiqueta_shmm(c):
    ab, r, s = c.split("_")
    return f"α={ab[1]} β={ab[3]} · reinic. {'sí' if r == 'RT' else 'no'} · suav. {'sí' if s == 'ST' else 'no'}"


fig, ax = plt.subplots(figsize=(6.6, 4.6))
from matplotlib.colors import LinearSegmentedColormap, LogNorm
cmap = LinearSegmentedColormap.from_list("azul", ["#cce3fd", "#84b9f3", "#2370cd", "#0e3d7e"])
im = ax.imshow(M, cmap=cmap, norm=LogNorm(vmin=M.min(), vmax=M.max()), aspect="auto")
ax.set_xticks(range(4), INST_LBL)
ax.set_yticks(range(len(orden)), [etiqueta_shmm(c) for c in orden], fontsize=8)
ax.grid(False)
for i in range(M.shape[0]):
    for j in range(M.shape[1]):
        v = M[i, j]
        ax.text(j, i, f"{v:.1f} %", ha="center", va="center", fontsize=7.5,
                color="white" if v > 60 else INK)
ax.set_title("SHMM: desviación media (%) por configuración e instancia\n(filas ordenadas por rango medio)",
             loc="left", color=INK, fontsize=10)
for s in ax.spines.values():
    s.set_visible(False)
fig.savefig(FIG / "f3_shmm.png")
plt.close(fig)

# Fig 4: comparación fase 4
cf = E["fase4"]["configs"]
barras([(f"SCH ({cf['SCH']})", dm(f"SCH|{cf['SCH']}")),
        (f"SHMP ({cf['SHMP']})", dm(f"SHMP|{cf['SHMP']}")),
        (f"SHMM ({cf['SHMM']})", dm(f"SHMM|{cf['SHMM']}")),
        ("Lin-Kernighan", dm("Lin-Kerninghan|base"))],
       "Fase 4: mejores configuraciones de la Práctica 3 (escala logarítmica)", "f4_fase4.png", log=True)

# Fig 5: comparación global
X = E["fase5_extra"]
barras([("P1 Búsqueda tabú", [X["P1_tabu"][i]["desv_media"] for i in INST]),
        ("P2 AG OX2 E=2 kB=2 kW=2", [X["P2_ox2"][i]["desv_media"] for i in INST]),
        (f"P3 SHMM ({cf['SHMM']})", dm(f"SHMM|{cf['SHMM']}")),
        ("P3 Lin-Kernighan", dm("Lin-Kerninghan|base"))],
       "Fase 5: comparación con las Prácticas 1 y 2 (escala logarítmica)", "f5_global.png", log=True)

# Fig 6: efecto de la reinicialización y el suavizado (mejora media % por instancia)
ef = E["efectos"]
fig, ax = plt.subplots(figsize=(6.6, 3.0))
x = np.arange(len(INST))
ser = [("SHMM: reinicialización", [ef["SHMM_reinic_por_inst"][i]["mejora_media_pct"] for i in INST]),
       ("SHMM: suavizado", [ef["SHMM_suav_por_inst"][i]["mejora_media_pct"] for i in INST]),
       ("SHMP: reinicialización", [ef["SHMP_reinic_por_inst"][i]["mejora_media_pct"] for i in INST])]
w = 0.8 / 3
for j, (lbl, v) in enumerate(ser):
    ax.bar(x + (j - 1) * w, v, w * 0.92, color=C[j], label=lbl, edgecolor="white", linewidth=0.6)
ax.axhline(0, color=AXIS, linewidth=0.8)
ax.set_xticks(x, INST_LBL)
ax.grid(axis="x", visible=False)
ax.set_ylabel("Reducción media del coste (%)")
ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1), fontsize=8)
ax.set_title("Efecto de activar cada mecanismo (comparación pareada, misma semilla)",
             loc="left", color=INK, fontsize=10)
fig.savefig(FIG / "f6_efectos.png")
plt.close(fig)

# Fig 7: tiempo e iteraciones en U1060 frente al resto
fig, ax = plt.subplots(figsize=(6.6, 3.0))
algs = [("SCH", f"SCH|{cf['SCH']}"), ("SHMP", f"SHMP|{cf['SHMP']}"),
        ("SHMM", f"SHMM|{cf['SHMM']}"), ("Lin-Kernighan", "Lin-Kerninghan|base")]
for j, (lbl, k) in enumerate(algs):
    ax.plot([130, 144, 280, 1060], [R[k][i]["tiempo"] for i in INST], marker="o", markersize=5,
            linewidth=2, color=C[j], label=lbl)
ax.axhline(600, color=C[7], linestyle="--", linewidth=1)
ax.text(140, 640, "límite de 600 s", color=INK2, fontsize=8)
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xticks([137, 280, 1060], ["130 / 144", "280", "1060"])
ax.minorticks_off()
ax.set_xlabel("Número de ciudades (n)")
ax.set_ylabel("Tiempo medio (s)")
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=8)
ax.set_title("Tiempo de ejecución frente al tamaño (mejor configuración de cada algoritmo)",
             loc="left", color=INK, fontsize=10)
fig.savefig(FIG / "f7_tiempos.png")
plt.close(fig)


# Fig 8: mejor solución (recorrido) — SHMM en PR144 y Lin-Kernighan en PR144
def leer_tsp(p):
    coords, dentro = {}, False
    for l in Path(p).read_text().splitlines():
        if l.strip().startswith("NODE_COORD_SECTION"):
            dentro = True; continue
        if dentro:
            t = l.split()
            if len(t) >= 3 and t[0].isdigit():
                coords[int(t[0])] = (float(t[1]), float(t[2]))
    return coords


def leer_tour(pdf):
    texto = ""
    for pag in PdfReader(str(pdf)).pages[:10]:
        texto += pag.extract_text() + "\n"
        if "]" in texto:
            break
    m = re.search(r"\[([\d,\s]+)\]", texto)
    return [int(v) for v in m.group(1).replace("\n", " ").split(",")]


def cruces(tour, c):
    pts = [c[v] for v in tour]
    n, k = len(pts), 0

    def ccw(a, b, d):
        return (d[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (d[0] - a[0])
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            p, q = pts[j], pts[(j + 1) % n]
            d1, d2, d3, d4 = ccw(a, b, p), ccw(a, b, q), ccw(p, q, a), ccw(p, q, b)
            if d1 * d2 < 0 and d3 * d4 < 0:
                k += 1
    return k


def longitud(tour, c):
    return sum(math.dist(c[tour[i]], c[tour[(i + 1) % len(tour)]]) for i in range(len(tour)))


PDFS = AQUI.parent / "experimentos" / "resultados" / "pdf"
coords = leer_tsp(AQUI.parent / "aplicacionTSP" / "pr144_fixed.tsp")
casos = [("SHMM (α=1, β=2, reinic. sí, suav. no)", "SHMM_a1b2_RT_SF_pr144_fixed_34567812.pdf"),
         ("Lin-Kernighan", "Lin-Kerninghan_base_pr144_fixed_34567812.pdf")]
info = {}
fig, axs = plt.subplots(1, 2, figsize=(6.8, 3.4))
for ax, (lbl, f) in zip(axs, casos):
    t = leer_tour(PDFS / f)
    assert sorted(t) == list(range(1, 145)), "recorrido no válido"
    L, k = longitud(t, coords), cruces(t, coords)
    info[f] = {"longitud": L, "cruces": k, "desv": 100 * (L - 58537) / 58537}
    xs = [coords[v][0] for v in t + t[:1]]; ys = [coords[v][1] for v in t + t[:1]]
    ax.plot(xs, ys, color=C[0], linewidth=1.1)
    ax.scatter(xs[:-1], ys[:-1], s=6, color=INK, zorder=3)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    coste_txt = f"{L:,.0f}".replace(",", ".")
    desv_txt = f"{info[f]['desv']:.2f}".replace(".", ",")
    ax.set_title(f"{lbl}\ncoste {coste_txt} · {desv_txt} % · {k} cruces",
                 fontsize=8.5, color=INK)
fig.savefig(FIG / "f8_mejor_solucion.png")
plt.close(fig)
(AQUI / "mejor_solucion.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
print("Figuras en", FIG, "\n", json.dumps(info, indent=1))
