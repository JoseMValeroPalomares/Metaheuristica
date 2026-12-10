"""
Estadísticas para la memoria de la Práctica 3.

Misma metodología que la Práctica 2: cada combinación instancia × semilla es un
bloque (4 × 3 = 12). Dentro de cada bloque se ordenan las configuraciones por
coste (rango 1 = mejor); gana la de menor rango medio. Significación: Friedman
(α = 0,05) con 3+ configuraciones y Wilcoxon emparejado con corrección de Holm
para ganador frente a cada rival.

Lee experimentos/resultados/resultados.csv y los datos de P1/P2 (transcritos de
sus memorias) y escribe memoria/estadisticas.json.
"""

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import friedmanchisquare, rankdata, wilcoxon

AQUI = Path(__file__).resolve().parent
CSV = AQUI.parent / "experimentos" / "resultados" / "resultados.csv"

INSTANCIAS = ["ch130", "pr144", "a280", "u1060"]
N = {"ch130": 130, "pr144": 144, "a280": 280, "u1060": 1060}
OPT = {"ch130": 6110, "pr144": 58537, "a280": 2579, "u1060": 224094}
SEMILLAS = ["12345678", "23456781", "34567812"]
BLOQUES = [(i, s) for i in INSTANCIAS for s in SEMILLAS]

# --- Prácticas 1 y 2: costes por semilla y tiempos medios (s), de sus memorias.
P1_TABU = {
    "ch130": [7339.62, 7567.95, 7228.37], "pr144": [91463.99, 88052.31, 86931.44],
    "a280": [3302.57, 3827.52, 3491.32], "u1060": [387611.71, 607034.29, 617524.99]}
P1_TABU_T = {"ch130": 0.150, "pr144": 0.087, "a280": 0.527, "u1060": 0.620}
P1_BL = {
    "ch130": [12238.21, 11237.36, 11690.79], "pr144": [169834.48, 183455.05, 175531.17],
    "a280": [6444.26, 7568.36, 6749.93], "u1060": [1033783.80, 1088946.20, 1072583.02]}
P1_BL_T = {"ch130": 0.007, "pr144": 0.005, "a280": 0.080, "u1060": 0.310}
P1_GREEDYA_DESV = {"ch130": 623.05, "pr144": 1047.05, "a280": 1048.31, "u1060": 2397.10}
P2_OX2 = {  # OX2 E=2 kB=2 kW=2, ganador de la P2
    "ch130": [13350.22, 12084.24, 11435.47], "pr144": [187960.47, 201622.94, 230845.02],
    "a280": [10542.56, 10065.26, 9881.84], "u1060": [3302893.19, 3120087.33, 2949033.93]}
P2_OX2_T = {"ch130": 0.222, "pr144": 0.232, "a280": 0.454, "u1060": 1.670}
P2_MOC = {  # MOC E=3 kB=3 kW=2, mejor MOC de la P2
    "ch130": [15968.69, 15810.00, 15168.08], "pr144": [256285.40, 259495.78, 236393.72],
    "a280": [12851.46, 11327.30, 11763.82], "u1060": [2970263.55, 2948873.82, 2890608.27]}
P2_MOC_T = {"ch130": 0.092, "pr144": 0.093, "a280": 0.147, "u1060": 0.509}


def desv(c, inst):
    return 100 * (c - OPT[inst]) / OPT[inst]


def cargar():
    datos = {}  # (alg, cfg) -> {(inst, semilla): fila}
    with open(CSV, encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            inst = f["instancia"].replace(".tsp", "").replace("_fixed", "")
            datos.setdefault((f["algoritmo"], f["config"]), {})[(inst, f["semilla"])] = {
                "coste": float(f["coste"]), "iters": int(f["iteraciones"]),
                "tiempo": float(f["tiempo_s"])}
    return datos


def matriz(cands):
    """cands: {nombre: {(inst, semilla): coste}} -> (nombres, matriz bloques×cands)."""
    nombres = list(cands)
    m = np.array([[cands[n][b] for n in nombres] for b in BLOQUES])
    return nombres, m


def holm(ps):
    orden = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, prev = [0.0] * len(ps), 0.0
    for k, i in enumerate(orden):
        prev = max(prev, min(1.0, (len(ps) - k) * ps[i]))
        adj[i] = prev
    return adj


def comparar(cands):
    nombres, m = matriz(cands)
    rangos = np.array([rankdata(fila) for fila in m])
    rmedio = rangos.mean(axis=0)
    # Un empate en el primer puesto cuenta como bloque ganado para todas las empatadas
    ganados = (m == m.min(axis=1, keepdims=True)).sum(axis=0)
    g = int(np.argmin(rmedio))
    res = {"nombres": nombres, "rango_medio": rmedio.round(3).tolist(),
           "bloques_ganados": ganados.tolist(), "ganador": nombres[g]}
    if len(nombres) >= 3:
        res["friedman_p"] = float(friedmanchisquare(*m.T).pvalue)
    rivales = [i for i in range(len(nombres)) if i != g]
    ps, mejor_en = [], []
    for i in rivales:
        d = m[:, g] - m[:, i]
        ps.append(float(wilcoxon(m[:, g], m[:, i]).pvalue) if np.any(d != 0) else 1.0)
        mejor_en.append(int((d < 0).sum()))
    adj = holm(ps) if len(nombres) >= 3 else ps
    res["wilcoxon"] = [{"rival": nombres[i], "p": ps[k], "p_holm": adj[k],
                        "ganador_mejor_en": mejor_en[k]} for k, i in enumerate(rivales)]
    return res


def efecto_pareado(pares):
    """pares: lista de (coste_A, coste_B). Wilcoxon A vs B."""
    a = np.array([p[0] for p in pares]); b = np.array([p[1] for p in pares])
    return {"n": len(pares), "A_mejor": int((a < b).sum()), "B_mejor": int((b < a).sum()),
            "empates": int((a == b).sum()),
            "p": float(wilcoxon(a, b).pvalue) if np.any(a != b) else 1.0,
            "mejora_media_pct": float(np.mean(100 * (b - a) / b))}


def resumen_cfg(filas):
    out = {}
    for inst in INSTANCIAS:
        cs = [filas[(inst, s)]["coste"] for s in SEMILLAS]
        out[inst] = {"costes": cs, "mejor": min(cs), "media": statistics.mean(cs),
                     "desv_tip": statistics.stdev(cs),
                     "desv_media": desv(statistics.mean(cs), inst),
                     "desv_mejor": desv(min(cs), inst),
                     "tiempo": statistics.mean(filas[(inst, s)]["tiempo"] for s in SEMILLAS),
                     "iters": statistics.mean(filas[(inst, s)]["iters"] for s in SEMILLAS)}
    out["desv_media_global"] = statistics.mean(out[i]["desv_media"] for i in INSTANCIAS)
    return out


def main():
    datos = cargar()
    costes = {k: {b: v[b]["coste"] for b in v} for k, v in datos.items()}
    E = {"resumen": {f"{a}|{c}": resumen_cfg(v) for (a, c), v in datos.items()}}

    def grupo(alg):
        return {c: costes[(a, c)] for (a, c) in costes if a == alg}

    # Fases 1-3
    for alg in ["SCH", "SHMP", "SHMM"]:
        E[f"fase_{alg}"] = comparar(grupo(alg))

    # Efectos de factores
    ab = ["a1b1", "a2b1", "a1b2"]
    shmp, shmm = grupo("SHMP"), grupo("SHMM")
    E["efectos"] = {
        "SHMP_reinic": efecto_pareado([(shmp[f"{x}_RT"][b], shmp[f"{x}_RF"][b])
                                       for x in ab for b in BLOQUES]),
        "SHMM_reinic": efecto_pareado([(shmm[f"{x}_RT_{s}"][b], shmm[f"{x}_RF_{s}"][b])
                                       for x in ab for s in ["ST", "SF"] for b in BLOQUES]),
        "SHMM_suav": efecto_pareado([(shmm[f"{x}_{r}_ST"][b], shmm[f"{x}_{r}_SF"][b])
                                     for x in ab for r in ["RT", "RF"] for b in BLOQUES]),
    }
    # Efecto de la reinicialización por instancia (SHMM y SHMP)
    E["efectos"]["SHMM_reinic_por_inst"] = {
        inst: efecto_pareado([(shmm[f"{x}_RT_{s}"][(inst, se)], shmm[f"{x}_RF_{s}"][(inst, se)])
                              for x in ab for s in ["ST", "SF"] for se in SEMILLAS])
        for inst in INSTANCIAS}
    E["efectos"]["SHMP_reinic_por_inst"] = {
        inst: efecto_pareado([(shmp[f"{x}_RT"][(inst, se)], shmp[f"{x}_RF"][(inst, se)])
                              for x in ab for se in SEMILLAS])
        for inst in INSTANCIAS}
    E["efectos"]["SHMM_suav_por_inst"] = {
        inst: efecto_pareado([(shmm[f"{x}_{r}_ST"][(inst, se)], shmm[f"{x}_{r}_SF"][(inst, se)])
                              for x in ab for r in ["RT", "RF"] for se in SEMILLAS])
        for inst in INSTANCIAS}
    # Identidades exactas RT == RF (reinicialización sin efecto)
    E["identicos"] = {
        "SHMP": sum(shmp[f"{x}_RT"][b] == shmp[f"{x}_RF"][b] for x in ab for b in BLOQUES),
        "SHMM": sum(shmm[f"{x}_RT_{s}"][b] == shmm[f"{x}_RF_{s}"][b]
                    for x in ab for s in ["ST", "SF"] for b in BLOQUES),
        "SHMP_por_inst": {i: sum(shmp[f"{x}_RT"][(i, s)] == shmp[f"{x}_RF"][(i, s)]
                                 for x in ab for s in SEMILLAS) for i in INSTANCIAS},
        "SHMM_por_inst": {i: sum(shmm[f"{x}_RT_{t}"][(i, s)] == shmm[f"{x}_RF_{t}"][(i, s)]
                                 for x in ab for t in ["ST", "SF"] for s in SEMILLAS)
                          for i in INSTANCIAS},
    }
    # Efecto alfa/beta: Friedman con bloques = (resto de parámetros × instancia × semilla)
    def friedman_ab(g, sufijos):
        m = np.array([[g[f"{x}{suf}"][b] for x in ab] for suf in sufijos for b in BLOQUES])
        r = np.array([rankdata(f) for f in m]).mean(axis=0)
        return {"rango_medio": dict(zip(ab, r.round(3).tolist())),
                "friedman_p": float(friedmanchisquare(*m.T).pvalue), "bloques": len(m)}
    E["efectos"]["SCH_ab"] = friedman_ab(grupo("SCH"), [""])
    E["efectos"]["SHMP_ab"] = friedman_ab(shmp, ["_RT", "_RF"])
    E["efectos"]["SHMM_ab"] = friedman_ab(shmm, ["_RT_ST", "_RT_SF", "_RF_ST", "_RF_SF"])

    # Fase 4
    g4 = {alg: costes[(alg, E[f"fase_{alg}"]["ganador"])] for alg in ["SCH", "SHMP", "SHMM"]}
    g4["Lin-Kerninghan"] = costes[("Lin-Kerninghan", "base")]
    E["fase4"] = comparar(g4)
    E["fase4"]["configs"] = {a: E[f"fase_{a}"]["ganador"] for a in ["SCH", "SHMP", "SHMM"]}

    # Fase 5: mejor P3 frente a mejores P1 y P2 (y mejor hormiga como referencia)
    def dic(d):
        return {(i, s): d[i][k] for i in INSTANCIAS for k, s in enumerate(SEMILLAS)}
    mejor_p3 = E["fase4"]["ganador"]
    mejor_cfg = "base" if mejor_p3 == "Lin-Kerninghan" else E[f"fase_{mejor_p3}"]["ganador"]
    g5 = {f"P3 {mejor_p3}": costes[(mejor_p3, mejor_cfg)],
          "P1 Búsqueda tabú": dic(P1_TABU), "P2 AG OX2 E=2 kB=2 kW=2": dic(P2_OX2)}
    E["fase5"] = comparar(g5)
    shmm_best = E["fase_SHMM"]["ganador"]
    g5b = dict(g5); g5b["P3 SHMM " + shmm_best] = costes[("SHMM", shmm_best)]
    E["fase5_con_hormigas"] = comparar(g5b)
    E["fase5_extra"] = {
        "P1_tabu": {i: {"costes": P1_TABU[i], "desv_media": desv(statistics.mean(P1_TABU[i]), i),
                        "desv_mejor": desv(min(P1_TABU[i]), i), "tiempo": P1_TABU_T[i]} for i in INSTANCIAS},
        "P1_bl": {i: {"desv_media": desv(statistics.mean(P1_BL[i]), i), "tiempo": P1_BL_T[i]} for i in INSTANCIAS},
        "P1_greedy_aleatorio": P1_GREEDYA_DESV,
        "P2_ox2": {i: {"costes": P2_OX2[i], "desv_media": desv(statistics.mean(P2_OX2[i]), i),
                       "desv_mejor": desv(min(P2_OX2[i]), i), "tiempo": P2_OX2_T[i]} for i in INSTANCIAS},
        "P2_moc": {i: {"desv_media": desv(statistics.mean(P2_MOC[i]), i), "tiempo": P2_MOC_T[i]} for i in INSTANCIAS},
    }
    (AQUI / "estadisticas.json").write_text(json.dumps(E, indent=1, ensure_ascii=False),
                                            encoding="utf-8")
    # Resumen por pantalla
    for k in ["fase_SCH", "fase_SHMP", "fase_SHMM", "fase4", "fase5", "fase5_con_hormigas"]:
        r = E[k]
        print(f"\n== {k}: ganador {r['ganador']}  Friedman p={r.get('friedman_p')}")
        for n, rm, gb in sorted(zip(r["nombres"], r["rango_medio"], r["bloques_ganados"]),
                                key=lambda t: t[1]):
            print(f"   {n:32s} rango {rm:.2f}  ganados {gb}/12")
        for w in r["wilcoxon"]:
            print(f"   vs {w['rival']:28s} p={w['p']:.4f} holm={w['p_holm']:.4f} mejor en {w['ganador_mejor_en']}/12")
    print("\n== efectos")
    for k, v in E["efectos"].items():
        print(k, json.dumps(v, ensure_ascii=False)[:400])
    print("identicos", E["identicos"])


if __name__ == "__main__":
    main()
