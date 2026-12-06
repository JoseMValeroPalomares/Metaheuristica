"""
Lanza todas las ejecuciones de la Práctica 3 con TSP.jar.

Cada ejecución (algoritmo + configuración + instancia + semilla) es un trabajo
independiente con su propio config.txt. Se ejecutan varios trabajos en paralelo,
cada uno en su propia copia de aplicacionTSP (carpetas "slot"), para que los PDF
de log/ no se pisen.

El PDF resultante se guarda en resultados/pdf/ con un nombre que incluye la
configuración, y su resumen (coste, iteraciones, tiempo) se añade a
resultados/resultados.csv. Si un PDF ya existe, ese trabajo se salta, así que
el script se puede interrumpir (Ctrl+C) y relanzar sin perder nada.

Uso:
    python ejecutar.py                 # todo, 5 en paralelo
    python ejecutar.py --paralelo 4
    python ejecutar.py --prueba        # pocas iteraciones, a resultados_prueba/
    python ejecutar.py --solo SCH      # sólo un algoritmo
    python ejecutar.py --lista         # muestra los trabajos sin ejecutar
"""

import argparse
import csv
import itertools
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
APP = AQUI.parent / "aplicacionTSP"

# ---------------------------------------------------------------- parámetros
INSTANCIAS = ["a280_fixed.tsp", "ch130.tsp", "pr144_fixed.tsp", "u1060_fixed.tsp"]
SEMILLAS = [12345678, 23456781, 34567812]
ALFA_BETA = [(1, 1), (2, 1), (1, 2)]
BOOLS = [True, False]

BASE = {
    "Iteraciones": "10000",
    "Segundos de ejecucion": "600",
    "Tamanio de la poblacion": "10",
    "Alfa": "1",
    "Beta": "1",
    "q0": "0.95",
    "Actualizacion global de feromona": "0.1",
    "Actualizacion local de feromona": "0.1",
    "Feromona inicial": "100",
    "Reinicializacion": "false",
    "Porcentaje de iteraciones para considerar estancamiento": "0.05",
    "Probabilidad de mutacion": "0.01",
    "Hormiga que aporta feromona": "mejor global",
    "Porcentaje de iteraciones inicial para usar mejor global": "0.08",
    "Suavizado de feromona": "false",
    "Porcentaje de reduccion de iteraciones": "0.005",
    "Numero de iteraciones para comprobar la convergencia": "100",
    "Factor de convergencia": "0.05",
    "Coeficiente de suavizado de feromona": "0.5",
    "Pbest": "0.05",
}

CAMPOS_CSV = ["algoritmo", "config", "alfa", "beta", "reinicializacion",
              "suavizado", "instancia", "semilla", "coste", "iteraciones",
              "tiempo_s", "pdf"]


def tf(b):
    return "true" if b else "false"


def generar_trabajos():
    """Sólo las combinaciones que pide el guion (22 configs x 4 x 3)."""
    configs = []  # (algoritmo, nombre_config, alfa, beta, reinic, suav)
    for a, b in ALFA_BETA:
        configs.append(("SCH", f"a{a}b{b}", a, b, None, None))
    for (a, b), r in itertools.product(ALFA_BETA, BOOLS):
        configs.append(("SHMP", f"a{a}b{b}_R{'T' if r else 'F'}", a, b, r, None))
    for (a, b), r, s in itertools.product(ALFA_BETA, BOOLS, BOOLS):
        configs.append(("SHMM", f"a{a}b{b}_R{'T' if r else 'F'}_S{'T' if s else 'F'}",
                        a, b, r, s))
    configs.append(("Lin-Kerninghan", "base", None, None, None, None))

    trabajos = []
    # Instancias grandes primero: así las largas no se quedan solas al final.
    orden_inst = ["u1060_fixed.tsp", "a280_fixed.tsp", "pr144_fixed.tsp", "ch130.tsp"]
    for inst in orden_inst:
        for cfg in configs:
            for semilla in SEMILLAS:
                alg, nombre, a, b, r, s = cfg
                trabajos.append(dict(algoritmo=alg, config=nombre, alfa=a, beta=b,
                                     reinicializacion=r, suavizado=s,
                                     instancia=inst, semilla=semilla))
    return trabajos


def texto_config(t, prueba):
    p = dict(BASE)
    if t["alfa"] is not None:
        p["Alfa"], p["Beta"] = str(t["alfa"]), str(t["beta"])
    if t["reinicializacion"] is not None:
        p["Reinicializacion"] = tf(t["reinicializacion"])
    if t["suavizado"] is not None:
        p["Suavizado de feromona"] = tf(t["suavizado"])
    if prueba:
        p["Iteraciones"], p["Segundos de ejecucion"] = "30", "20"
    lineas = [f"Archivos={t['instancia']}",
              f"Semillas={t['semilla']}",
              f"Algoritmos={t['algoritmo']}"]
    lineas += [f"{k}={v}" for k, v in p.items()]
    return "\n".join(lineas)


def nombre_pdf(t):
    inst = t["instancia"].replace(".tsp", "")
    return f"{t['algoritmo']}_{t['config']}_{inst}_{t['semilla']}.pdf"


# ------------------------------------------------------------------ lectura
def leer_resumen(pdf):
    from pypdf import PdfReader
    # En instancias grandes (u1060) el recorrido ocupa varias páginas y el
    # coste aparece en la 2ª o 3ª: se lee hasta encontrar el tiempo.
    paginas = PdfReader(str(pdf)).pages
    texto = ""
    for pag in paginas[:10]:
        texto += pag.extract_text() + "\n"
        if re.search(r"Tiempo de ejecuci.n:\s*[\d.]+", texto):
            break
    coste = re.search(r"Coste:\s*([\d.]+)", texto)
    iters = re.search(r"iteraciones realizadas:\s*(\d+)", texto)
    tiempo = re.search(r"Tiempo de ejecuci.n:\s*([\d.]+)", texto)
    return (float(coste.group(1)) if coste else None,
            int(iters.group(1)) if iters else None,
            float(tiempo.group(1)) if tiempo else None)


# ---------------------------------------------------------------- ejecución
def pdf_completo(pdf):
    try:
        with open(pdf, "rb") as fh:
            fh.seek(max(0, pdf.stat().st_size - 64))
            return b"%%EOF" in fh.read()
    except OSError:
        return False


def esperar_pdf(proc, dir_log):
    """TSP.jar deja un pool de hilos sin cerrar y la JVM tarda 60 s en salir
    tras terminar. En cuanto el PDF está escrito del todo (acaba en %%EOF y su
    tamaño no cambia durante 2 s) se cierra el proceso."""
    tam_anterior, estable_desde = -1, None
    while proc.poll() is None:
        time.sleep(0.5)
        pdfs = list(dir_log.glob("*.pdf"))
        if len(pdfs) != 1:
            continue
        tam = pdfs[0].stat().st_size
        if tam != tam_anterior:
            tam_anterior, estable_desde = tam, time.time()
        elif time.time() - estable_desde >= 2 and pdf_completo(pdfs[0]):
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            return


def preparar_slot(i, base):
    slot = base / f"slot{i}"
    if not slot.exists():
        slot.mkdir(parents=True)
        shutil.copy2(APP / "TSP.jar", slot / "TSP.jar")
        shutil.copytree(APP / "parametros", slot / "parametros")
        for inst in INSTANCIAS:
            shutil.copy2(APP / inst, slot / inst)
    (slot / "log").mkdir(exist_ok=True)
    return slot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paralelo", type=int, default=5)
    ap.add_argument("--prueba", action="store_true")
    ap.add_argument("--solo", help="SCH, SHMP, SHMM o Lin-Kerninghan")
    ap.add_argument("--instancia", help="p. ej. ch130")
    ap.add_argument("--lista", action="store_true")
    ap.add_argument("--xmx", default="2g")
    args = ap.parse_args()

    for inst in INSTANCIAS:
        if not (APP / inst).exists():
            sys.exit(f"Falta {APP / inst}")

    salida = AQUI / ("resultados_prueba" if args.prueba else "resultados")
    dir_pdf = salida / "pdf"
    dir_pdf.mkdir(parents=True, exist_ok=True)
    csv_path = salida / "resultados.csv"

    trabajos = generar_trabajos()
    if args.solo:
        trabajos = [t for t in trabajos if t["algoritmo"] == args.solo]
    if args.instancia:
        trabajos = [t for t in trabajos if t["instancia"].startswith(args.instancia)]
    pendientes = [t for t in trabajos if not (dir_pdf / nombre_pdf(t)).exists()]

    print(f"Trabajos: {len(trabajos)}  ya hechos: {len(trabajos) - len(pendientes)}"
          f"  pendientes: {len(pendientes)}  en paralelo: {args.paralelo}")
    if args.lista:
        for t in pendientes:
            print("  ", nombre_pdf(t))
        return
    if not pendientes:
        return

    trabajo_dir = AQUI / "trabajo"
    trabajo_dir.mkdir(exist_ok=True)
    # Evita lanzar dos copias a la vez: compartirían las carpetas slot y
    # mezclarían resultados.
    cerrojo = trabajo_dir / "EN_EJECUCION.lock"
    try:
        fd = os.open(cerrojo, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        # Si el proceso que dejó el cerrojo ya no existe (ventana cerrada),
        # se ignora el cerrojo viejo.
        pid = cerrojo.read_text().strip()
        vivo = pid.isdigit() and pid in subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True, text=True, errors="replace").stdout
        if not vivo:
            cerrojo.write_text(str(os.getpid()))
        else:
            sys.exit(f"Ya hay un ejecutar.py en marcha (o se cerró mal). Si estás "
                 f"seguro de que no, borra {cerrojo} y vuelve a lanzarlo.")
    import atexit
    atexit.register(lambda: cerrojo.unlink(missing_ok=True))

    slots = queue.Queue()
    for i in range(args.paralelo):
        slots.put(preparar_slot(i, trabajo_dir))

    lock = threading.Lock()
    hechos = [0]
    t0 = time.time()

    parar = threading.Event()
    procesos = set()

    def ejecutar(t):
        if parar.is_set():
            return
        slot = slots.get()
        try:
            for f in (slot / "log").glob("*.pdf"):
                f.unlink()
            (slot / "config.txt").write_text(texto_config(t, args.prueba), encoding="utf-8")
            ini = time.time()
            salida_java = slot / "salida_java.txt"
            with open(salida_java, "w", encoding="utf-8", errors="replace") as fh:
                proc = subprocess.Popen(
                    ["java", f"-Xmx{args.xmx}", "-jar", "TSP.jar", "config.txt"],
                    cwd=slot, stdout=fh, stderr=subprocess.STDOUT)
                procesos.add(proc)
                try:
                    esperar_pdf(proc, slot / "log")
                finally:
                    procesos.discard(proc)
            if parar.is_set():
                return
            pdfs = list((slot / "log").glob("*.pdf"))
            nombre = nombre_pdf(t)
            if len(pdfs) != 1 or not pdf_completo(pdfs[0]):
                with lock:
                    print(f"[ERROR] {nombre}: {len(pdfs)} PDFs generados. Salida: "
                          f"{salida_java.read_text(errors='replace').strip()[-300:]}")
                return
            coste, iters, tiempo = leer_resumen(pdfs[0])
            if coste is None:
                with lock:
                    print(f"[ERROR] {nombre}: no se pudo leer el coste del PDF")
                return
            destino = dir_pdf / nombre
            shutil.move(str(pdfs[0]), destino)
            fila = {k: t[k] for k in CAMPOS_CSV if k in t}
            fila.update(coste=coste, iteraciones=iters, tiempo_s=tiempo, pdf=nombre)
            with lock:
                nuevo = not csv_path.exists()
                with open(csv_path, "a", newline="", encoding="utf-8") as fh:
                    w = csv.DictWriter(fh, fieldnames=CAMPOS_CSV)
                    if nuevo:
                        w.writeheader()
                    w.writerow(fila)
                hechos[0] += 1
                trans = time.time() - t0
                resto = trans / hechos[0] * (len(pendientes) - hechos[0])
                print(f"[{hechos[0]}/{len(pendientes)}] {nombre}: coste={coste} "
                      f"iters={iters} t={time.time() - ini:.0f}s  "
                      f"(queda ~{resto / 3600:.1f} h)", flush=True)
        except Exception as e:
            with lock:
                print(f"[ERROR] {nombre_pdf(t)}: {e!r}")
        finally:
            slots.put(slot)

    ex = ThreadPoolExecutor(max_workers=args.paralelo)
    futuros = [ex.submit(ejecutar, t) for t in pendientes]
    try:
        while any(not f.done() for f in futuros):
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nParando: se cancelan las ejecuciones en curso. Las terminadas "
              "se conservan; vuelve a lanzar el script para continuar.")
        parar.set()
        for p in list(procesos):
            p.kill()
        ex.shutdown(wait=True, cancel_futures=True)
        return
    ex.shutdown()
    print(f"Terminado en {(time.time() - t0) / 3600:.2f} h")


if __name__ == "__main__":
    main()
