"""
Resume resultados/resultados.csv en tablas para la memoria.

Para cada algoritmo + configuración + instancia calcula, sobre las 3 semillas:
mejor coste, coste medio, desviación típica, % de desviación media respecto al
óptimo conocido (TSPLIB), iteraciones y tiempo medios.

Genera:
    resultados/resumen.csv            todas las filas
    resultados/resumen.md             tablas por fase (SCH, SHMP, SHMM, comparación)

Uso:
    python analizar.py [--prueba]
"""

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent

OPTIMOS = {"a280": 2579, "ch130": 6110, "pr144": 58537, "u1060": 224094}
INSTANCIAS = ["ch130", "pr144", "a280", "u1060"]


def inst_corta(nombre):
    return nombre.replace(".tsp", "").replace("_fixed", "")


def cargar(csv_path):
    grupos = defaultdict(list)
    with open(csv_path, encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            if not f["coste"]:
                continue
            clave = (f["algoritmo"], f["config"], inst_corta(f["instancia"]))
            grupos[clave].append(f)
    filas = []
    for (alg, cfg, inst), fs in grupos.items():
        costes = [float(f["coste"]) for f in fs]
        media = statistics.mean(costes)
        filas.append(dict(
            algoritmo=alg, config=cfg, instancia=inst, n=len(costes),
            mejor=min(costes), media=media,
            desv=statistics.stdev(costes) if len(costes) > 1 else 0.0,
            pct_mejor=100 * (min(costes) - OPTIMOS[inst]) / OPTIMOS[inst],
            pct_media=100 * (media - OPTIMOS[inst]) / OPTIMOS[inst],
            iters=statistics.mean(float(f["iteraciones"] or 0) for f in fs),
            tiempo=statistics.mean(float(f["tiempo_s"] or 0) for f in fs),
        ))
    return filas


def ranking(filas, alg):
    """Configs de un algoritmo ordenadas por % de desviación media (media de instancias)."""
    por_cfg = defaultdict(list)
    for f in filas:
        if f["algoritmo"] == alg:
            por_cfg[f["config"]].append(f["pct_media"])
    return sorted(((statistics.mean(v), c, len(v)) for c, v in por_cfg.items()))


def tabla_fase(filas, alg):
    rk = ranking(filas, alg)
    if not rk:
        return f"\n## {alg}\n\n(sin datos)\n"
    idx = {(f["config"], f["instancia"]): f for f in filas if f["algoritmo"] == alg}
    out = [f"\n## {alg}\n",
           "Coste medio (± desv. típica) y % de desviación media sobre el óptimo.\n",
           "| Config | " + " | ".join(INSTANCIAS) + " | % medio |",
           "|---" * (len(INSTANCIAS) + 2) + "|"]
    for pct, cfg, _ in rk:
        celdas = []
        for inst in INSTANCIAS:
            f = idx.get((cfg, inst))
            celdas.append(f"{f['media']:.1f} ± {f['desv']:.1f} ({f['pct_media']:.1f} %)"
                          if f else "—")
        out.append(f"| {cfg} | " + " | ".join(celdas) + f" | **{pct:.2f}** |")
    out.append(f"\nMejor configuración de {alg}: **{rk[0][1]}**\n")
    return "\n".join(out)


def tabla_comparacion(filas):
    out = ["\n## Comparación de la práctica 3 (mejor config de cada algoritmo)\n",
           "| Algoritmo | Config | " + " | ".join(INSTANCIAS) + " | % medio |",
           "|---" * (len(INSTANCIAS) + 3) + "|"]
    for alg in ["SCH", "SHMP", "SHMM", "Lin-Kerninghan"]:
        rk = ranking(filas, alg)
        if not rk:
            continue
        pct, cfg, _ = rk[0]
        idx = {f["instancia"]: f for f in filas
               if f["algoritmo"] == alg and f["config"] == cfg}
        celdas = [f"mejor {idx[i]['mejor']:.1f} / media {idx[i]['media']:.1f} "
                  f"({idx[i]['pct_media']:.1f} %)" if i in idx else "—"
                  for i in INSTANCIAS]
        out.append(f"| {alg} | {cfg} | " + " | ".join(celdas) + f" | **{pct:.2f}** |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prueba", action="store_true")
    args = ap.parse_args()
    carpeta = AQUI / ("resultados_prueba" if args.prueba else "resultados")
    filas = cargar(carpeta / "resultados.csv")
    filas.sort(key=lambda f: (f["algoritmo"], f["config"], INSTANCIAS.index(f["instancia"])))

    campos = list(filas[0].keys())
    with open(carpeta / "resumen.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        for f in filas:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in f.items()})

    incompletas = [f for f in filas if f["n"] < 3]
    md = ["# Resultados Práctica 3\n",
          "Óptimos (TSPLIB): " + ", ".join(f"{k}={v}" for k, v in OPTIMOS.items()) + "\n"]
    if incompletas:
        md.append(f"> Aviso: {len(incompletas)} combinaciones tienen menos de 3 semillas.\n")
    for alg in ["SCH", "SHMP", "SHMM", "Lin-Kerninghan"]:
        md.append(tabla_fase(filas, alg))
    md.append(tabla_comparacion(filas))
    (carpeta / "resumen.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"\nEscrito {carpeta / 'resumen.csv'} y {carpeta / 'resumen.md'}")


if __name__ == "__main__":
    main()
