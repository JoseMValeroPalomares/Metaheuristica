"""Genera la memoria de análisis de la Práctica 3 en .docx (python-docx)."""

import json
import statistics
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

AQUI = Path(__file__).resolve().parent
FIG = AQUI / "figuras"
E = json.loads((AQUI / "estadisticas.json").read_text(encoding="utf-8"))
MS = json.loads((AQUI / "mejor_solucion.json").read_text(encoding="utf-8"))
R = E["resumen"]
X = E["fase5_extra"]
INST = ["ch130", "pr144", "a280", "u1060"]
UP = {"ch130": "CH130", "pr144": "PR144", "a280": "A280", "u1060": "U1060"}
OPT = {"ch130": 6110, "pr144": 58537, "a280": 2579, "u1060": 224094}
SEM = ["12345678", "23456781", "34567812"]
SALIDA = AQUI / "Carofiglio-Pajares-Valero-Palomares-Guion3.docx"

AZUL = RGBColor(0x1B, 0x3A, 0x5C)
GRIS = RGBColor(0x59, 0x59, 0x59)


# ------------------------------------------------------------------ formato
def es(x, d=1):
    """Número en formato español: 1.234,5"""
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pv(p):
    if p < 0.001:
        return "< 0,001"
    return es(p, 3)


def nombre_cfg(alg, c):
    if alg == "Lin-Kerninghan":
        return "Lin-Kernighan"
    partes = c.split("_")
    ab = partes[0]
    t = f"α={ab[1]}, β={ab[3]}"
    for p in partes[1:]:
        if p[0] == "R":
            t += f", reinic. {'sí' if p[1] == 'T' else 'no'}"
        if p[0] == "S":
            t += f", suav. {'sí' if p[1] == 'T' else 'no'}"
    return t


doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for m in ("left_margin", "right_margin"):
    setattr(sec, m, Cm(2.3))
sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)

st = doc.styles
st["Normal"].font.name = "Calibri"
st["Normal"].font.size = Pt(11)
st["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st["Normal"].paragraph_format.space_after = Pt(6)
st["Normal"].paragraph_format.line_spacing = 1.12
for nivel, tam in [(1, 16), (2, 13), (3, 11.5)]:
    h = st[f"Heading {nivel}"]
    h.font.name = "Calibri"
    rf = h.element.rPr.rFonts  # quitar las fuentes de tema para que use Calibri
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rf.get(qn(a)) is not None:
            del rf.attrib[qn(a)]
    h.font.size = Pt(tam)
    h.font.bold = True
    h.font.color.rgb = AZUL
    pf = h.paragraph_format
    pf.space_before = Pt(18 if nivel == 1 else 12)
    pf.space_after = Pt(6)
    pf.keep_with_next = True
for nombre in ("List Bullet",):
    st[nombre].font.name = "Calibri"
    st[nombre].font.size = Pt(11)


def P(texto="", bold=False, italic=False, size=None, align=None, color=None, after=None):
    p = doc.add_paragraph()
    if texto:
        add_runs(p, texto, bold=bold, italic=italic, size=size, color=color)
    if align:
        p.alignment = align
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def add_runs(p, texto, bold=False, italic=False, size=None, color=None):
    """Admite **negrita** en línea."""
    texto = texto.replace("= < ", "< ")
    trozos = texto.split("**")
    for i, t in enumerate(trozos):
        if not t:
            continue
        r = p.add_run(t)
        r.bold = bold or (i % 2 == 1)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = color
    return p


def B(texto, nivel=0):
    p = doc.add_paragraph(style="List Bullet" if nivel == 0 else "List Bullet 2")
    add_runs(p, texto)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(3)
    return p


def H(texto, nivel=1):
    return doc.add_heading(texto, level=nivel)


def ecuacion(partes):
    """partes: lista de (texto, 'sup'|'sub'|None)"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for t, tipo in partes:
        r = p.add_run(t)
        r.font.name = "Cambria Math"
        r.font.size = Pt(11.5)
        r.italic = tipo != "txt"
        if tipo == "sup":
            r.font.superscript = True
        elif tipo == "sub":
            r.font.subscript = True
    return p


def pie(texto):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(texto.replace("= < ", "< "))
    r.italic = True
    r.font.size = Pt(9)
    r.font.color.rgb = GRIS
    p.paragraph_format.space_after = Pt(10)
    return p


def figura(fichero, texto, ancho=16):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(FIG / fichero), width=Cm(ancho))
    pie(texto)


def sombrear(celda, color):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def tabla(cabecera, filas, anchos, tam=8.5, negritas=None, alinear_izq=(0,), pie_txt=None):
    """negritas: set de (fila, col) en negrita."""
    negritas = negritas or set()
    t = doc.add_table(rows=1 + len(filas), cols=len(cabecera))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, (txt, w) in enumerate(zip(cabecera, anchos)):
        c = t.rows[0].cells[j]
        c.width = Cm(w)
        c.text = ""
        r = c.paragraphs[0].add_run(txt)
        r.bold = True
        r.font.size = Pt(tam)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        sombrear(c, "1B3A5C")
    for i, fila in enumerate(filas):
        for j, (txt, w) in enumerate(zip(fila, anchos)):
            c = t.rows[i + 1].cells[j]
            c.width = Cm(w)
            c.text = ""
            par = c.paragraphs[0]
            r = par.add_run(str(txt))
            r.font.size = Pt(tam)
            r.bold = (i, j) in negritas
            par.alignment = WD_ALIGN_PARAGRAPH.LEFT if j in alinear_izq else WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.space_after = Pt(0)
            if i % 2 == 1:
                sombrear(c, "EEF3F8")
    # repetir cabecera si la tabla cruza página
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    trPr.append(th)
    if pie_txt:
        pie(pie_txt)
    return t


def salto():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def campo(par, instr):
    r = par.add_run()
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate")
    tx = OxmlElement("w:t"); tx.text = "Actualiza el índice: clic derecho → Actualizar campo."
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end")
    for el in (f1, it, f2, tx, f3):
        r._r.append(el)


# ===================================================================== PORTADA
for _ in range(5):
    P("")
P("PRÁCTICA 3", bold=True, size=26, align=WD_ALIGN_PARAGRAPH.CENTER, color=AZUL, after=4)
P("Estudio comparativo de Sistemas de Hormigas", size=17, align=WD_ALIGN_PARAGRAPH.CENTER, after=2)
P("para el Problema del Viajante de Comercio (TSP)", size=17, align=WD_ALIGN_PARAGRAPH.CENTER, after=30)
datos_portada = [
    ("Alumno 1", "Marco Carofiglio Pajares — 77382906G"),
    ("Alumno 2", "José María Valero Palomares — 78280274G"),
    ("Guion", "Práctica 3 — Sistemas de hormigas para el TSP"),
    ("Clase", "1"),
    ("Grupo", "2"),
    ("Algoritmos", "Sistema de Colonia de Hormigas (SCH) · Sistema de Hormigas Max-Min (SHMM) · "
                   "Sistema de Hormigas Mejor-Peor (SHMP) · Lin-Kernighan"),
]
t = doc.add_table(rows=len(datos_portada), cols=2)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (k, v) in enumerate(datos_portada):
    a, b = t.rows[i].cells
    a.width, b.width = Cm(3.5), Cm(11.5)
    a.text, b.text = "", ""
    ra = a.paragraphs[0].add_run(k); ra.bold = True; ra.font.color.rgb = AZUL
    b.paragraphs[0].add_run(v)
salto()

# ====================================================================== ÍNDICE
H("Índice", 1)
campo(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u')
salto()

# Encabezado y pie (a partir de aquí, misma sección; la portada también lo lleva,
# lo que es aceptable en Word: se puede marcar "primera página diferente").
sec.different_first_page_header_footer = True
hp = sec.header.paragraphs[0]
hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
r = hp.add_run("Metaheurísticas · Práctica 3 · Sistemas de hormigas para el TSP")
r.font.size = Pt(8.5); r.font.color.rgb = GRIS
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
campo_pag = fp
r = fp.add_run()
for tipo, txt in (("begin", None), ("instr", "PAGE"), ("separate", None), ("text", "1"), ("end", None)):
    if tipo == "instr":
        el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = txt
    elif tipo == "text":
        el = OxmlElement("w:t"); el.text = txt
    else:
        el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), tipo)
    r._r.append(el)

# ============================================================ 1. INTRODUCCIÓN
H("1. Introducción y objetivos", 1)
P("En esta práctica se realiza un estudio comparativo de los Sistemas de Hormigas implementados en la "
  "aplicación TSP.jar para el Problema del Viajante de Comercio (TSP) simétrico y euclídeo. Se estudian tres "
  "algoritmos de Optimización basada en Colonias de Hormigas (OCH) —el **Sistema de Colonia de Hormigas "
  "(SCH)**, el **Sistema de Hormigas Max-Min (SHMM)** y el **Sistema de Hormigas Mejor-Peor (SHMP)**— y, como "
  "referencia de búsqueda local, el algoritmo de **Lin-Kernighan (LK)**.")
P("Los objetivos son: (1) analizar la influencia de los parámetros de cada algoritmo (pesos α y β de la regla "
  "de transición, reinicialización y suavizado de feromona) y determinar la mejor configuración de cada uno; "
  "(2) comparar entre sí los mejores Sistemas de Hormigas y Lin-Kernighan; y (3) comparar el mejor algoritmo de "
  "esta práctica con los mejores de las Prácticas 1 (búsqueda local y trayectorias) y 2 (algoritmos genéticos).")
P("Para que la comparación con las prácticas anteriores sea directa, se usan las mismas instancias (salvo "
  "D18512, que el guion no incluye en esta práctica), las mismas tres semillas, el mismo equipo y la misma "
  "metodología estadística de comparación que en la Práctica 2.")

# ============================================================ 2. ALGORITMOS
H("2. Algoritmos estudiados", 1)
H("2.1. Regla de transición y papel de α y β", 2)
P("En todos los Sistemas de Hormigas cada hormiga construye un recorrido completo añadiendo ciudades una a "
  "una. Estando en la ciudad i, la probabilidad de elegir como siguiente una ciudad j no visitada (conjunto Nᵢ) es:")
ecuacion([("p", None), ("ij", "sub"), (" = ", "txt"), ("τ", None), ("ij", "sub"), ("α", "sup"),
          (" · η", None), ("ij", "sub"), ("β", "sup"), ("  /  Σ", "txt"), ("l∈Ni", "sub"), (" τ", None),
          ("il", "sub"), ("α", "sup"), (" · η", None), ("il", "sub"), ("β", "sup"),
          ("        con  η", "txt"), ("ij", "sub"), (" = 1 / d", "txt"), ("ij", "sub")])
P("donde τᵢⱼ es la feromona del arco (información aprendida por la colonia) y ηᵢⱼ la información heurística "
  "(inversa de la distancia). El exponente **α** regula el peso de la feromona y **β** el de la heurística. Lo que "
  "determina el comportamiento es su **relación**: con α = β = 1 ambos factores pesan igual; con α = 2, β = 1 "
  "domina lo aprendido (más intensificación); y con α = 1, β = 2 domina la distancia, lo que acerca la "
  "construcción a un vecino más cercano aleatorizado. La combinación α = β = 2 no se estudia porque "
  "(τ·η)² ordena las ciudades exactamente igual que τ·η; solo concentra algo más la distribución, por lo que "
  "aportaría poca información adicional frente a α = β = 1.")

H("2.2. Sistema de Colonia de Hormigas (SCH)", 2)
B("**Regla de transición pseudoaleatoria proporcional**: con probabilidad q₀ = 0,95 la hormiga elige "
  "directamente la ciudad con mayor τᵢⱼ^α·ηᵢⱼ^β (explotación); en otro caso, aplica la regla probabilística "
  "anterior (exploración).")
B("**Actualización local (online)**: cada vez que una hormiga recorre un arco, parte de su feromona se evapora "
  "hacia el valor inicial (φ = 0,1), lo que reduce la probabilidad de que las siguientes hormigas repitan los "
  "mismos arcos y mantiene la diversidad dentro de la iteración.")
B("**Actualización global**: al final de cada iteración solo la mejor hormiga (aquí, la mejor global) deposita "
  "feromona en sus arcos, con evaporación ρ = 0,1.")

H("2.3. Sistema de Hormigas Max-Min (SHMM)", 2)
B("Solo el mejor recorrido (global o de la iteración) aporta feromona, con evaporación ρ = 0,1 y sin "
  "actualización local, y la feromona de cada arco se limita al intervalo [τmin, τmax]. El límite inferior se calcula a partir de Pbest = 0,05 y evita que un arco llegue a "
  "tener probabilidad nula.")
B("Toda la matriz se inicializa con la feromona máxima, lo que fuerza una gran exploración al principio.")
B("**Reinicialización**: si la búsqueda se estanca (5 % de las iteraciones sin mejora, es decir, 500 "
  "iteraciones), la matriz de feromona se reinicia a τmax.")
B("**Suavizado de feromona**: cada 100 iteraciones se comprueba la convergencia (factor 0,05); si se ha "
  "producido, la feromona de cada arco se acerca a τmax de forma proporcional (coeficiente δ = 0,5). Es una "
  "diversificación más suave que la reinicialización, porque conserva parte de lo aprendido.")

H("2.4. Sistema de Hormigas Mejor-Peor (SHMP)", 2)
B("Mantiene la regla de transición probabilística del Sistema de Hormigas clásico (sin q₀).")
B("Actualización muy explotativa: evapora todos los rastros, refuerza solo los arcos de la mejor solución "
  "global y penaliza los de la peor solución de la iteración que no están en la mejor.")
B("**Mutación de la feromona** (probabilidad 0,01 por arco) para diversificar y **reinicialización** de la "
  "matriz cuando la búsqueda se estanca (mismo criterio del 5 %).")

H("2.5. Lin-Kernighan (LK)", 2)
P("Búsqueda local que mejora un recorrido inicial mediante intercambios de aristas k-opt, con k variable y "
  "elegido según la ganancia obtenida. No usa feromona ni construcción probabilística y termina al alcanzar "
  "un óptimo local. En los ficheros de resultados de la aplicación, el número de «iteraciones» de LK es muy "
  "bajo (entre 4 y 11), porque cada iteración es una pasada completa de mejora sobre el recorrido.")

# ============================================================ 3. EXPERIMENTOS
H("3. Diseño experimental", 1)
H("3.1. Instancias, semillas y parámetros", 2)
tabla(["Instancia", "n", "Óptimo conocido"],
      [[UP[i], es(n, 0), es(OPT[i], 0)] for i, n in zip(INST, [130, 144, 280, 1060])],
      [4, 3, 4], tam=9, pie_txt="Tabla 1. Instancias utilizadas (TSPLIB) y su óptimo conocido.")
P("Se usan las mismas tres semillas que en las Prácticas 1 y 2: **12345678, 23456781 y 34567812**. Los "
  "parámetros comunes son los fijados en el guion (Tabla 2).")
param = [
    ("Iteraciones / tiempo máximo", "10.000 iteraciones o 600 s", "Todos"),
    ("Tamaño de la población", "10 hormigas", "SCH, SHMM, SHMP"),
    ("α / β", "(1,1), (2,1), (1,2)", "SCH, SHMM, SHMP"),
    ("q₀", "0,95", "SCH"),
    ("Actualización global de feromona (evaporación)", "0,1", "SCH, SHMM, SHMP"),
    ("Actualización local de feromona", "0,1", "SCH"),
    ("Feromona inicial", "100", "SCH, SHMP"),
    ("Hormiga que aporta feromona", "mejor global", "SCH, SHMM"),
    ("% de iteraciones inicial para usar mejor global", "0,08", "SCH, SHMM"),
    ("% de reducción de iteraciones", "0,005", "SCH, SHMM"),
    ("Reinicialización", "true / false", "SHMM, SHMP"),
    ("% de iteraciones para considerar estancamiento", "0,05 (500 iteraciones)", "SHMM, SHMP"),
    ("Probabilidad de mutación", "0,01", "SHMP"),
    ("Suavizado de feromona", "true / false", "SHMM"),
    ("Iteraciones para comprobar la convergencia", "100", "SHMM"),
    ("Factor de convergencia", "0,05", "SHMM"),
    ("Coeficiente de suavizado", "0,5", "SHMM"),
    ("Pbest", "0,05", "SHMM"),
]
tabla(["Parámetro", "Valor", "Algoritmos"], [list(x) for x in param], [7, 4.2, 5.2], tam=8.5,
      alinear_izq=(0, 2), pie_txt="Tabla 2. Parámetros de las ejecuciones. La columna «Algoritmos» se ha "
      "comprobado en el código de TSP.jar: el manual indica que la actualización local afecta también a SHMM y "
      "SHMP, pero solo la usa SCH; SHMM y SHMP usan el parámetro de actualización global como tasa de evaporación.")
P("Combinando los valores pendientes se obtienen **22 configuraciones**: 3 de SCH (α, β), 6 de SHMP (α, β × "
  "reinicialización), 12 de SHMM (α, β × reinicialización × suavizado) y 1 de Lin-Kernighan. Con 4 instancias y "
  "3 semillas, se han realizado **264 ejecuciones**. Cada algoritmo se ejecuta solo con los parámetros que le "
  "afectan: por ejemplo, SCH no usa la reinicialización ni el suavizado, por lo que no se repite para esos valores.")

H("3.2. Entorno y procedimiento de ejecución", 2)
P("Entorno: AMD Ryzen 5 2600 (6 núcleos, 12 hilos), 16 GB de RAM, Windows 11 y OpenJDK 25.0.4.1, el mismo "
  "equipo que en las Prácticas 1 y 2. Las ejecuciones se lanzaron con un script en Python que genera un fichero "
  "de configuración por ejecución y ejecuta TSP.jar por línea de comandos, con **5 ejecuciones en paralelo**, "
  "cada una en su propia copia de la aplicación. Cada resultado se identifica por algoritmo, configuración, "
  "instancia y semilla, y de su informe se extraen el coste, las iteraciones y el tiempo.")
P("Dos observaciones sobre el criterio de parada:")
B("En CH130, PR144 y A280 los Sistemas de Hormigas completan siempre las 10.000 iteraciones. En **U1060 todos "
  "agotan los 600 s** y realizan solo entre unas 1.400 y 2.600 iteraciones; en esa instancia el factor limitante "
  "es el tiempo.")
B("Como varias ejecuciones compartían el procesador, el número de iteraciones alcanzado en U1060 y los tiempos "
  "dependen en parte de la carga del equipo en cada momento. Todas las configuraciones se ejecutaron en las "
  "mismas condiciones, pero las diferencias de tiempo pequeñas no deben interpretarse.")

H("3.3. Metodología de comparación", 2)
P("La calidad se mide con la desviación respecto al óptimo, Desv = 100·(coste − óptimo)/óptimo. Como en la "
  "Práctica 2, y dado que las desviaciones tienen escalas muy distintas según la instancia (del ~1 % en PR144 "
  "a más del 1.000 % en U1060), no se promedian directamente para decidir. Cada combinación instancia × semilla "
  "forma un **bloque** (4 × 3 = 12 bloques); dentro de cada bloque se ordenan las configuraciones por coste y "
  "gana la de **menor rango medio**. Si dos configuraciones obtienen exactamente el mismo coste en un bloque, "
  "reciben la media de los puestos que ocupan (por ejemplo, 1,5 si empatan en el primero).")
P("Significación: cuando se comparan 3 o más configuraciones se aplica el **test de Friedman** sobre los 12 "
  "bloques (α = 0,05), y para comparar el ganador con cada rival el **test de Wilcoxon emparejado con corrección "
  "de Holm**. Para estudiar el efecto de un parámetro aislado (reinicialización, suavizado) se emparejan las "
  "configuraciones que solo difieren en ese parámetro, con la misma semilla e instancia, y se aplica Wilcoxon.")
P("En las comparaciones de Wilcoxon, «mejor en X/12 bloques» solo cuenta victorias estrictas; los bloques "
  "empatados se descartan.")

# ============================================================ 4. RESULTADOS
H("4. Resultados", 1)
P("La Tabla 3 resume la desviación media (%) de las tres semillas para cada configuración e instancia. Los "
  "costes de cada semilla, la desviación típica, el tiempo y las iteraciones se detallan en el Anexo A.")
filas, neg = [], set()
orden_algs = [("SCH", ["a1b1", "a2b1", "a1b2"]),
              ("SHMP", [f"{x}_{r}" for x in ["a1b1", "a2b1", "a1b2"] for r in ["RT", "RF"]]),
              ("SHMM", [f"{x}_{r}_{s}" for x in ["a1b1", "a2b1", "a1b2"] for r in ["RT", "RF"] for s in ["ST", "SF"]]),
              ("Lin-Kerninghan", ["base"])]
mejor_col = {i: min(R[k][i]["desv_media"] for k in R) for i in INST}
for alg, cfgs in orden_algs:
    for c in cfgs:
        k = f"{alg}|{c}"
        fila = [("Lin-Kernighan" if alg == "Lin-Kerninghan" else alg), nombre_cfg(alg, c) if alg != "Lin-Kerninghan" else "—"]
        for j, i in enumerate(INST):
            v = R[k][i]["desv_media"]
            fila.append(es(v, 1))
            if v == mejor_col[i]:
                neg.add((len(filas), 2 + j))
        fila.append(es(R[k]["desv_media_global"], 1))
        filas.append(fila)
tabla(["Alg.", "Configuración", "CH130", "PR144", "A280", "U1060", "Media"], filas,
      [1.9, 5.8, 1.7, 1.7, 1.7, 1.7, 1.7], tam=8, negritas=neg, alinear_izq=(0, 1),
      pie_txt="Tabla 3. Desviación media (%) respecto al óptimo por configuración e instancia (3 semillas). "
              "En negrita, la mejor de cada instancia. «Media» es la media aritmética de las cuatro instancias, "
              "solo orientativa.")

# ============================================================ 5. ANÁLISIS


def tabla_fase(alg, clave, num, titulo):
    F = E[clave]
    orden = sorted(range(len(F["nombres"])), key=lambda k: F["rango_medio"][k])
    filas, neg = [], set()
    mejor = {i: min(R[f"{alg}|{F['nombres'][k]}"][i]["desv_media"] for k in orden) for i in INST}
    for fi, k in enumerate(orden):
        c = F["nombres"][k]
        fila = [nombre_cfg(alg, c)]
        for j, i in enumerate(INST):
            v = R[f"{alg}|{c}"][i]["desv_media"]
            fila.append(es(v, 1))
            if v == mejor[i]:
                neg.add((fi, 1 + j))
        fila += [es(F["rango_medio"][k], 2), f"{F['bloques_ganados'][k]}/12"]
        if c == F["ganador"]:
            neg.add((fi, 0)); neg.add((fi, 5))
        filas.append(fila)
    fr = f" Friedman: p = {pv(F['friedman_p'])}." if "friedman_p" in F else ""
    tabla(["Configuración", "CH130", "PR144", "A280", "U1060", "Rango medio", "Bloques ganados"], filas,
          [5.6, 1.6, 1.6, 1.6, 1.6, 1.8, 1.9], tam=8.5, negritas=neg,
          pie_txt=f"Tabla {num}. {titulo} Desviación media (%) por instancia, rango medio (menor es mejor) y "
                  f"bloques ganados (un empate en el primer puesto cuenta para todas las empatadas, por lo que la "
                  f"columna puede sumar más de 12). En negrita, el ganador y la mejor desviación de cada "
                  f"instancia.{fr}")


def frase_wilcoxon(clave, alg=None):
    F = E[clave]
    partes = []
    for w in F["wilcoxon"]:
        n = nombre_cfg(alg, w["rival"]) if alg else w["rival"]
        sig = "significativa" if w["p_holm"] < 0.05 else "no significativa"
        partes.append(f"{n}: {sig} (el ganador es mejor en {w['ganador_mejor_en']}/12 bloques, "
                      f"p ajustado = {pv(w['p_holm'])})")
    return "Comparación del ganador con cada rival (Wilcoxon-Holm): " + "; ".join(partes) + "."


ef = E["efectos"]
H("5. Análisis de resultados", 1)

# ---- Fase 1
H("5.1. Fase 1: Sistema de Colonia de Hormigas (SCH)", 2)
tabla_fase("SCH", "fase_SCH", 4, "Fase 1: configuraciones de SCH.")
P(frase_wilcoxon("fase_SCH", "SCH"))
figura("f1_sch.png", "Figura 1. SCH: desviación media por instancia de las tres configuraciones.")
s = {c: R[f"SCH|{c}"] for c in ["a1b1", "a2b1", "a1b2"]}
P(f"La mejor configuración de SCH es **α = 1, β = 2** (rango medio {es(E['fase_SCH']['rango_medio'][E['fase_SCH']['nombres'].index('a1b2')], 2)}, "
  f"9 de 12 bloques ganados) y la diferencia es **significativa** (Friedman p = {pv(E['fase_SCH']['friedman_p'])}): "
  f"supera a α = β = 1 en los 12 bloques y a α = 2, β = 1 en 9 de 12. Sus desviaciones medias son "
  f"{es(s['a1b2']['ch130']['desv_media'])} % en CH130, {es(s['a1b2']['pr144']['desv_media'])} % en PR144, "
  f"{es(s['a1b2']['a280']['desv_media'])} % en A280 y {es(s['a1b2']['u1060']['desv_media'])} % en U1060.")
P("La explicación está en la regla de transición de SCH: con q₀ = 0,95, el 95 % de las decisiones son la "
  "elección voraz de la ciudad con mayor τ^α·η^β. Con β = 2 esa elección favorece con fuerza los arcos cortos, "
  "por lo que cada hormiga construye un recorrido parecido a un vecino más cercano, y la feromona solo tiene que "
  "corregirlo localmente. Con α = β = 1 la información heurística pesa menos y, al comienzo, cuando la feromona "
  "aún no discrimina, las elecciones son peores: es la peor configuración en tres de las cuatro instancias.")
P(f"El caso de **A280** es la excepción: allí gana α = 2, β = 1 ({es(s['a2b1']['a280']['desv_media'])} % "
  f"frente a {es(s['a1b2']['a280']['desv_media'])} %), y son precisamente los 3 bloques que gana esta "
  "configuración. A280 es un problema de taladrado con las ciudades dispuestas en una rejilla muy regular, con "
  "muchos vecinos a la misma distancia. En esa situación η no permite desempatar, y una posible explicación es "
  "que un mayor peso de la feromona (α = 2) ayuda a decidir entre arcos equivalentes según lo aprendido. En el "
  f"otro extremo, en U1060 α = 2 es la peor opción ({es(s['a2b1']['u1060']['desv_media'])} %): con solo unas 2.400 "
  "iteraciones en 600 s, reforzar tanto lo aprendido hace converger la colonia demasiado pronto sobre "
  "recorridos todavía malos.")

# ---- Fase 2
H("5.2. Fase 2: Sistema de Hormigas Mejor-Peor (SHMP)", 2)
tabla_fase("SHMP", "fase_SHMP", 5, "Fase 2: configuraciones de SHMP.")
P(frase_wilcoxon("fase_SHMP", "SHMP"))
figura("f2_shmp.png", "Figura 2. SHMP: desviación media por instancia de las seis configuraciones (escala logarítmica).")
sp = ef["SHMP_reinic"]; ab = ef["SHMP_ab"]["rango_medio"]
P(f"La mejor configuración es **α = 1, β = 2 sin reinicialización** (rango medio "
  f"{es(min(E['fase_SHMP']['rango_medio']), 2)}). El test de Friedman es muy significativo (p = "
  f"{pv(E['fase_SHMP']['friedman_p'])}), pero toda la diferencia viene de **α y β**: el ganador supera a las "
  f"cuatro configuraciones con β = 1 en los 12 bloques, mientras que frente a su gemela con reinicialización la "
  f"diferencia **no es significativa** (p ajustado = {pv(E['fase_SHMP']['wilcoxon'][-1]['p_holm'] if E['fase_SHMP']['wilcoxon'][-1]['rival']=='a1b2_RT' else [w for w in E['fase_SHMP']['wilcoxon'] if w['rival']=='a1b2_RT'][0]['p_holm'])}).")
B(f"**Efecto de α y β.** Agrupando los dos valores de reinicialización (24 bloques), los rangos medios son "
  f"{es(ab['a1b2'], 2)} para α = 1, β = 2, {es(ab['a1b1'], 2)} para α = β = 1 y {es(ab['a2b1'], 2)} para α = 2, "
  f"β = 1 (Friedman p = {pv(ef['SHMP_ab']['friedman_p'])}). El orden es el mismo en las 24 comparaciones. "
  f"El salto es enorme: de un ~97 % de desviación media con β = 2 a más del 300 % con α = β = 1 y más del 500 % "
  f"con α = 2.")
B(f"**Efecto de la reinicialización.** Comparando cada configuración con y sin reinicialización (36 pares), la "
  f"reinicialización es mejor en {sp['A_mejor']}, peor en {sp['B_mejor']} y hay {sp['empates']} empates exactos "
  f"(Wilcoxon p = {pv(sp['p'])}): **no tiene un efecto apreciable** en SHMP. Los 8 empates son de U1060, donde "
  f"8 de los 9 pares dan exactamente el mismo coste.")
P("Que la reinicialización no ayude se explica por cómo actualiza la feromona SHMP. Solo refuerza la mejor "
  "solución global y además penaliza la peor, así que la feromona se concentra muy deprisa en un recorrido. "
  "Como su regla de transición es la del Sistema de Hormigas clásico, sin la elección voraz con q₀, la "
  "construcción depende mucho de esa feromona concentrada. Cuando se reinicia la matriz, la colonia vuelve a "
  "converger rápidamente a una solución de calidad parecida. En U1060, además, con unas 2.200 iteraciones y un "
  "umbral de estancamiento de 500 iteraciones, si llega a reiniciarse ya no le queda tiempo para mejorar la "
  "mejor solución anterior. Como ambas versiones comparten semilla, son idénticas hasta el primer reinicio, y de "
  "ahí los empates exactos.")
P("SHMP es, con diferencia, el peor de los tres Sistemas de Hormigas en estas condiciones (≈ 97 % frente a "
  "27–37 % de los otros dos). Su actualización tan explotativa y la ausencia de la regla q₀ hacen que dependa "
  "por completo de β = 2 para construir recorridos razonables.")

# ---- Fase 3
H("5.3. Fase 3: Sistema de Hormigas Max-Min (SHMM)", 2)
tabla_fase("SHMM", "fase_SHMM", 6, "Fase 3: configuraciones de SHMM.")
P(frase_wilcoxon("fase_SHMM", "SHMM"))
figura("f3_shmm.png", "Figura 3. SHMM: desviación media por configuración e instancia (filas ordenadas por rango medio).", 15.5)
F3 = E["fase_SHMM"]
w_gemela = [w for w in F3["wilcoxon"] if w["rival"] == "a1b2_RT_ST"][0]
P(f"La mejor configuración es **α = 1, β = 2, con reinicialización y sin suavizado** (rango medio "
  f"{es(min(F3['rango_medio']), 2)}; Friedman p = {pv(F3['friedman_p'])}). Le sigue a muy poca distancia la "
  f"misma configuración con suavizado; la diferencia entre ambas **no es significativa** (6/12 bloques, p "
  f"ajustado = {pv(w_gemela['p_holm'])}), por lo que en la práctica son equivalentes. El ganador sí es "
  f"significativamente mejor que las otras diez configuraciones, incluidas las dos con β = 2 sin "
  f"reinicialización (11/12 bloques). Analizando cada factor por separado:")
abm = ef["SHMM_ab"]["rango_medio"]; rm = ef["SHMM_reinic"]; sm = ef["SHMM_suav"]
rpi = ef["SHMM_reinic_por_inst"]; spi = ef["SHMM_suav_por_inst"]
B(f"**α y β** es el factor más importante. Agrupando el resto de parámetros (48 bloques), α = 1, β = 2 tiene "
  f"rango medio {es(abm['a1b2'], 2)}, es decir, **es la mejor en los 48 casos**; α = β = 1 queda en "
  f"{es(abm['a1b1'], 2)} y α = 2, β = 1 en {es(abm['a2b1'], 2)} (Friedman p = {pv(ef['SHMM_ab']['friedman_p'])}). "
  f"Las cuatro primeras configuraciones de la Tabla 6 son las cuatro con β = 2.")
B(f"**Reinicialización**: es el segundo factor en importancia. En los 72 pares que solo difieren en ella, la "
  f"versión con reinicialización es mejor en {rm['A_mejor']}, peor en {rm['B_mejor']} y empata en "
  f"{rm['empates']} (Wilcoxon p = {pv(rm['p'])}), con una reducción media del coste del "
  f"{es(rm['mejora_media_pct'])} %. El efecto disminuye con el tamaño: "
  f"{es(rpi['ch130']['mejora_media_pct'])} % en CH130 y {es(rpi['pr144']['mejora_media_pct'])} % en PR144 (mejor "
  f"en 18 de 18 pares en ambas), {es(rpi['a280']['mejora_media_pct'])} % en A280 y "
  f"{es(rpi['u1060']['mejora_media_pct'])} % en U1060.")
B(f"**Suavizado**: tiene un efecto positivo pero pequeño. Es mejor en {sm['A_mejor']} de 72 pares, peor en "
  f"{sm['B_mejor']} y empata en {sm['empates']} (p = {pv(sm['p'])}), con una reducción media del "
  f"{es(sm['mejora_media_pct'])} %. Ayuda en CH130 ({es(spi['ch130']['mejora_media_pct'])} %, p = "
  f"{pv(spi['ch130']['p'])}) y A280 ({es(spi['a280']['mejora_media_pct'])} %, p = {pv(spi['a280']['p'])}), no es "
  f"significativo en PR144 (p = {pv(spi['pr144']['p'])}) y no influye en U1060 (9 empates de 18).")
figura("f6_efectos.png", "Figura 4. Reducción media del coste al activar cada mecanismo, por instancia (pares con la misma semilla "
       "que solo difieren en ese parámetro).")
g = lambda c: R[f"SHMM|{c}"]["desv_media_global"]
P(f"La interacción entre reinicialización y suavizado explica por qué el ganador no usa suavizado. El "
  f"suavizado mejora la media en cinco de las seis parejas (α, β, reinicialización), pero no en la mejor: con "
  f"α = 1, β = 2 y reinicialización, la versión sin suavizado obtiene {es(g('a1b2_RT_SF'), 2)} % de media y la "
  f"versión con suavizado {es(g('a1b2_RT_ST'), 2)} %; sin reinicialización, en cambio, el suavizado sí ayuda "
  f"({es(g('a1b2_RF_ST'), 2)} % frente a {es(g('a1b2_RF_SF'), 2)} %). Ambos mecanismos persiguen lo mismo: "
  f"devolver diversidad a una matriz de feromona estancada. Cuando ya existe la reinicialización, que es la "
  f"versión fuerte, el suavizado resulta redundante. Cuando no existe, el suavizado es la única vía de escape "
  f"y sí aporta.")
P("Al igual que en SHMP, la reinicialización pierde efecto en U1060 porque con el límite de 600 s solo se "
  "realizan unas 1.500–2.500 iteraciones: con un umbral de 500 iteraciones sin mejora hay pocas ocasiones de "
  "reiniciar, y la que llega a producirse apenas tiene tiempo de dar fruto (4 de los 18 pares dan exactamente "
  "el mismo coste). En las instancias pequeñas, con 10.000 iteraciones, la colonia se estanca varias veces y "
  "cada reinicio le permite explorar de nuevo desde τmax, lo que explica mejoras de casi el 15 %.")
P("SHMM es el mejor de los tres Sistemas de Hormigas: su mejor configuración tiene una desviación media de "
  f"{es(R['SHMM|a1b2_RT_SF']['desv_media_global'], 1)} % frente al {es(R['SCH|a1b2']['desv_media_global'], 1)} % "
  f"del mejor SCH. Los límites [τmin, τmax] impiden que la feromona se concentre del todo en un recorrido, lo que "
  "mantiene la exploración, y la reinicialización recupera la diversidad cuando aun así la colonia se estanca.")

# ---- Fase 4
H("5.4. Fase 4: comparación de los algoritmos de la Práctica 3", 2)
F4 = E["fase4"]; cf = F4["configs"]
orden = sorted(range(4), key=lambda k: F4["rango_medio"][k])
filas, neg = [], set()
keys4 = {"SCH": f"SCH|{cf['SCH']}", "SHMP": f"SHMP|{cf['SHMP']}", "SHMM": f"SHMM|{cf['SHMM']}",
         "Lin-Kerninghan": "Lin-Kerninghan|base"}
mejor = {i: min(R[keys4[a]][i]["desv_media"] for a in keys4) for i in INST}
for fi, k in enumerate(orden):
    a = F4["nombres"][k]
    lbl = "Lin-Kernighan" if a == "Lin-Kerninghan" else f"{a} ({nombre_cfg(a, cf[a])})"
    fila = [lbl]
    for j, i in enumerate(INST):
        v = R[keys4[a]][i]["desv_media"]
        fila.append(f"{es(v, 1)}  ({es(R[keys4[a]][i]['tiempo'], 0)} s)")
        if v == mejor[i]:
            neg.add((fi, 1 + j))
    fila += [es(F4["rango_medio"][k], 2), f"{F4['bloques_ganados'][k]}/12"]
    if a == F4["ganador"]:
        neg.add((fi, 0))
    filas.append(fila)
tabla(["Algoritmo", "CH130", "PR144", "A280", "U1060", "Rango medio", "Bloques ganados"], filas,
      [5.4, 1.9, 1.9, 1.9, 1.9, 1.6, 1.7], tam=8, negritas=neg,
      pie_txt=f"Tabla 7. Fase 4: mejor configuración de cada algoritmo. Desviación media (%) y, entre paréntesis, "
              f"tiempo medio. Friedman: p = {pv(F4['friedman_p'])}.")
P(frase_wilcoxon("fase4").replace("Lin-Kerninghan", "Lin-Kernighan"))
figura("f4_fase4.png", "Figura 5. Fase 4: desviación media por instancia de la mejor configuración de cada algoritmo (escala logarítmica).")
lk, sh = R["Lin-Kerninghan|base"], R[keys4["SHMM"]]
P(f"Por rango medio gana **Lin-Kernighan** (rango {es(F4['rango_medio'][F4['nombres'].index('Lin-Kerninghan')], 2)}, "
  f"8 de 12 bloques) y su desviación media es la menor ({es(lk['desv_media_global'], 1)} % frente a "
  f"{es(sh['desv_media_global'], 1)} % del mejor SHMM). Sin embargo, **la diferencia con SHMM y con SCH no es "
  f"significativa**: solo es significativa frente a SHMP. El motivo es que el ganador depende de la instancia:")
B(f"En **PR144** los Sistemas de Hormigas son claramente mejores: SHMM obtiene {es(sh['pr144']['desv_media'], 1)} % "
  f"y SCH {es(R[keys4['SCH']]['pr144']['desv_media'], 1)} %, frente al {es(lk['pr144']['desv_media'], 1)} % de "
  f"Lin-Kernighan. Los 3 bloques de PR144 los gana un Sistema de Hormigas (dos SHMM y uno SCH).")
B(f"En **CH130** están muy igualados ({es(lk['ch130']['desv_media'], 1)} % LK frente a "
  f"{es(sh['ch130']['desv_media'], 1)} % SHMM; SHMM gana en la semilla 23456781).")
B(f"En **A280 y U1060** Lin-Kernighan es muy superior ({es(lk['a280']['desv_media'], 1)} % y "
  f"{es(lk['u1060']['desv_media'], 1)} % frente a {es(sh['a280']['desv_media'], 1)} % y "
  f"{es(sh['u1060']['desv_media'], 1)} %). En U1060 los Sistemas de Hormigas solo disponen de ~2.400 "
  f"iteraciones, mientras que Lin-Kernighan converge a su óptimo local en {es(lk['u1060']['tiempo'], 0)} s.")
P(f"En tiempo, Lin-Kernighan es mucho más eficiente: tarda menos de 3 s en las tres instancias pequeñas y "
  f"{es(lk['u1060']['tiempo'], 0)} s en U1060, frente a 40–220 s de los Sistemas de Hormigas en las pequeñas y "
  f"los 600 s del límite en U1060. Por calidad media y por coste computacional, **el mejor algoritmo de la "
  f"Práctica 3 es Lin-Kernighan**, y el mejor Sistema de Hormigas es SHMM (α = 1, β = 2, con reinicialización, "
  f"sin suavizado), estadísticamente indistinguible de LK sobre los 12 bloques y el mejor en las instancias "
  f"tipo PR144.")
P("Llama la atención que Lin-Kernighan obtenga en PR144 una desviación del 18,8 %, mucho peor que en las otras "
  "instancias pequeñas. Como se ve en la sección 7, su mejor recorrido en PR144 todavía tiene 5 cruces de "
  "aristas, lo que indica que la implementación usada se detiene en un óptimo local que ni siquiera es "
  "2-óptimo. PR144 tiene las ciudades agrupadas en bloques compactos, muy separados entre sí, y equivocarse "
  "en el orden de visita de los bloques cuesta mucho; las hormigas, que construyen el recorrido entero "
  "guiadas por la distancia y la feromona, resuelven mejor ese orden global.")

# ---- Fase 5
H("5.5. Fase 5: comparación global con las Prácticas 1 y 2", 2)
P("Se compara el mejor algoritmo de esta práctica, **Lin-Kernighan**, con el mejor de la Práctica 1, la "
  "**Búsqueda tabú** con memoria a corto y largo plazo y oscilación estratégica, y con el mejor de la Práctica 2, "
  "el **AG generacional OX2 con E = 2, kBest = 2 y kWorst = 2**. Se usan las cuatro instancias comunes y las "
  "mismas tres semillas; los resultados de las prácticas anteriores se toman de sus memorias. Como referencia, "
  "también se incluye el mejor Sistema de Hormigas (SHMM).")
F5 = E["fase5_con_hormigas"]
algs5 = [("P1 · Greedy aleatorio", {i: X["P1_greedy_aleatorio"][i] for i in INST}, None),
         ("P1 · Búsqueda local (DLB)", {i: X["P1_bl"][i]["desv_media"] for i in INST}, {i: X["P1_bl"][i]["tiempo"] for i in INST}),
         ("P1 · Búsqueda tabú", {i: X["P1_tabu"][i]["desv_media"] for i in INST}, {i: X["P1_tabu"][i]["tiempo"] for i in INST}),
         ("P2 · AG OX2 E=2 kB=2 kW=2", {i: X["P2_ox2"][i]["desv_media"] for i in INST}, {i: X["P2_ox2"][i]["tiempo"] for i in INST}),
         ("P2 · AG MOC E=3 kB=3 kW=2", {i: X["P2_moc"][i]["desv_media"] for i in INST}, {i: X["P2_moc"][i]["tiempo"] for i in INST}),
         ("P3 · SCH (α=1, β=2)", {i: R[keys4["SCH"]][i]["desv_media"] for i in INST}, {i: R[keys4["SCH"]][i]["tiempo"] for i in INST}),
         ("P3 · SHMP (α=1, β=2, reinic. no)", {i: R[keys4["SHMP"]][i]["desv_media"] for i in INST}, {i: R[keys4["SHMP"]][i]["tiempo"] for i in INST}),
         ("P3 · SHMM (α=1, β=2, reinic. sí, suav. no)", {i: sh[i]["desv_media"] for i in INST}, {i: sh[i]["tiempo"] for i in INST}),
         ("P3 · Lin-Kernighan", {i: lk[i]["desv_media"] for i in INST}, {i: lk[i]["tiempo"] for i in INST})]
mejor = {i: min(a[1][i] for a in algs5) for i in INST}
filas, neg = [], set()
for fi, (n, d, tt) in enumerate(algs5):
    fila = [n]
    for j, i in enumerate(INST):
        t_txt = "" if tt is None else f"  ({es(tt[i], 2) if tt[i] < 10 else es(tt[i], 0)} s)"
        fila.append(es(d[i], 1) + t_txt)
        if d[i] == mejor[i]:
            neg.add((fi, 1 + j))
    fila.append(es(statistics.mean(d.values()), 1))
    filas.append(fila)
tabla(["Algoritmo", "CH130", "PR144", "A280", "U1060", "Media"], filas,
      [5.6, 2.3, 2.3, 2.3, 2.3, 1.6], tam=8, negritas=neg,
      pie_txt="Tabla 8. Comparación global: desviación media (%) y, entre paréntesis, tiempo medio de los "
              "principales algoritmos de las tres prácticas. En negrita, la mejor desviación de cada instancia.")
w5 = {w["rival"]: w for w in F5["wilcoxon"]}
P(f"Con el criterio de rangos sobre los 12 bloques (Friedman p = {pv(E['fase5']['friedman_p'])}), "
  f"**Lin-Kernighan gana los 12 bloques** frente a la Búsqueda tabú y frente al AG (Wilcoxon-Holm, p ajustado = "
  f"{pv(E['fase5']['wilcoxon'][0]['p_holm'])} en ambos casos). Al añadir el mejor SHMM, el orden por rango medio "
  f"es Lin-Kernighan ({es(F5['rango_medio'][F5['nombres'].index('P3 Lin-Kerninghan')], 2)}), SHMM "
  f"({es(F5['rango_medio'][[k for k, n in enumerate(F5['nombres']) if n.startswith('P3 SHMM')][0]], 2)}), Búsqueda "
  f"tabú ({es(F5['rango_medio'][F5['nombres'].index('P1 Búsqueda tabú')], 2)}) y AG "
  f"({es(F5['rango_medio'][F5['nombres'].index('P2 AG OX2 E=2 kB=2 kW=2')], 2)}).")
figura("f5_global.png", "Figura 6. Comparación global: desviación media por instancia del mejor algoritmo de cada práctica "
       "y del mejor Sistema de Hormigas (escala logarítmica).")
P("**Ganador global: Lin-Kernighan (Práctica 3).** Frente a la Búsqueda tabú reduce la desviación media de "
  f"{es(X['P1_tabu']['ch130']['desv_media'], 1)} % a {es(lk['ch130']['desv_media'], 1)} % en CH130, de "
  f"{es(X['P1_tabu']['pr144']['desv_media'], 1)} % a {es(lk['pr144']['desv_media'], 1)} % en PR144, de "
  f"{es(X['P1_tabu']['a280']['desv_media'], 1)} % a {es(lk['a280']['desv_media'], 1)} % en A280 y de "
  f"{es(X['P1_tabu']['u1060']['desv_media'], 1)} % a {es(lk['u1060']['desv_media'], 1)} % en U1060. Frente al AG "
  f"de la Práctica 2 la diferencia es de un orden de magnitud en todas las instancias.")
P("El mejor Sistema de Hormigas también supera a los algoritmos de las prácticas anteriores en tres de las "
  f"cuatro instancias. En A280 empata en la práctica con la Búsqueda tabú ({es(sh['a280']['desv_media'], 2)} % "
  f"frente a {es(X['P1_tabu']['a280']['desv_media'], 2)} %). La clave de esta mejora está en el tipo de "
  "información que explota cada familia de algoritmos:")
B("**Práctica 1 (trayectorias).** El operador de intercambio de dos ciudades no puede deshacer un cruce de "
  "aristas, porque para eso hace falta invertir un tramo (2-opt). Por eso la Búsqueda tabú se queda en "
  "recorridos con cruces, y su mejor solución en CH130 tenía 4. Su ventaja es la rapidez: 10.000 iteraciones "
  "en menos de 1 s.")
B("**Práctica 2 (genéticos).** Los cruces OX2 y MOC heredan orden y posiciones, no aristas, y la mutación por "
  "intercambio es muy disruptiva. Con 50.000 evaluaciones apenas se mejora la población inicial, y su mejor "
  "solución en CH130 tenía 42 cruces.")
B("**Práctica 3, Sistemas de Hormigas.** La feromona es una memoria **sobre aristas**: aprende qué pares de "
  "ciudades conviene unir, que es justo lo que determina el coste en el TSP, y la heurística η = 1/d hace que "
  "cada recorrido se construya ya con arcos cortos. Su inconveniente es el coste: O(m·n²) por iteración, que "
  "con el límite de 600 s penaliza mucho a U1060.")
B("**Práctica 3, Lin-Kernighan.** Trabaja directamente sobre aristas con movimientos k-opt de profundidad "
  "variable, que eliminan los cruces y reordenan tramos enteros. Por eso es el más preciso de las tres "
  "prácticas, y dentro de esta práctica el más rápido.")
P("Una precaución al interpretar la comparación: los presupuestos no son iguales. La Búsqueda tabú usa 10.000 "
  "iteraciones (menos de 1 s), el AG 50.000 evaluaciones (menos de 2 s en estas instancias) y los Sistemas de "
  "Hormigas hasta 600 s. Por eso la ventaja de las hormigas sobre la Práctica 1 se obtiene a cambio de un "
  "tiempo varios órdenes de magnitud mayor. Lin-Kernighan, en cambio, supera a la Búsqueda tabú con tiempos "
  "también de pocos segundos en las instancias pequeñas (0,3–2,3 s frente a 0,1–0,5 s), aunque en U1060 es "
  "bastante más lento (139 s frente a 0,6 s) a cambio de una desviación nueve veces menor.")

# ============================================================ 6. TIEMPOS
H("6. Tiempos, desviaciones e influencia del tamaño", 1)
figura("f7_tiempos.png", "Figura 7. Tiempo medio frente al número de ciudades (escala log-log) para la mejor configuración de cada algoritmo.")
t_sch = R[keys4["SCH"]]
pred = t_sch["a280"]["tiempo"] * (1060 / 280) ** 2
P(f"**Sistemas de Hormigas.** Cada iteración construye m = 10 recorridos y cada paso de construcción evalúa las "
  f"ciudades no visitadas, por lo que el coste por iteración es O(m·n²). El tiempo crece en consecuencia: el "
  f"mejor SCH tarda {es(t_sch['ch130']['tiempo'], 0)} s en CH130 y {es(t_sch['a280']['tiempo'], 0)} s en A280 "
  f"(×{es(t_sch['a280']['tiempo'] / t_sch['ch130']['tiempo'], 1)} para un tamaño ×2,15, cercano al "
  f"×{es((280 / 130) ** 2, 1)} que predice n²). Extrapolando a U1060, completar las 10.000 iteraciones llevaría "
  f"unos {es(pred, 0)} s, por lo que en 600 s solo cabe en torno al {es(100 * 600 / pred, 0)} % de las "
  f"iteraciones (unas {es(10000 * 600 / pred, 0)}). El valor observado, unas {es(t_sch['u1060']['iters'], 0)} "
  f"iteraciones, es del mismo orden que esa estimación. Esto explica el gran salto de la desviación en U1060 (del 37–52 % en A280 al 59–74 % en U1060 "
  f"para SHMM y SCH): la colonia no tiene tiempo de converger.")
P(f"**Lin-Kernighan.** Su tiempo crece de forma superlineal ({es(lk['a280']['tiempo'], 0)} s en A280 y "
  f"{es(lk['u1060']['tiempo'], 0)} s en U1060), pero converge siempre antes del límite, y su desviación crece "
  f"poco con el tamaño (5,9–18,8 %).")
P("**Desviaciones.** Igual que en las Prácticas 1 y 2, la desviación de todos los algoritmos aumenta con n, "
  "aunque en esta práctica el efecto es mucho menor. Las instancias de tamaño parecido (CH130, PR144 y A280) "
  "se diferencian más por su distribución espacial que por su tamaño: PR144, con ciudades agrupadas en "
  "bloques, es la más fácil para las hormigas (2,1 %) y la más difícil para Lin-Kernighan (18,8 %).")
dt = lambda k, i: 100 * R[k][i]["desv_tip"] / OPT[i]  # desviación típica en puntos porcentuales
P("**Robustez.** La variabilidad entre semillas es pequeña en las mejores configuraciones. Por ejemplo, la "
  f"desviación típica de SHMM es de {es(dt(keys4['SHMM'], 'ch130'), 2)} puntos porcentuales en CH130 y "
  f"{es(dt(keys4['SHMM'], 'a280'), 2)} en A280. Las configuraciones con α = 2 o β = 1 son menos estables: por "
  f"ejemplo, SHMM con α = 2, β = 1, sin reinicialización ni suavizado, llega a "
  f"{es(dt('SHMM|a2b1_RF_SF', 'ch130'), 2)} puntos en CH130.")

# ============================================================ 7. MEJOR SOLUCIÓN
H("7. Análisis de la mejor solución obtenida", 1)
best = MS["SHMM_a1b2_RT_SF_pr144_fixed_34567812.pdf"]; lkb = MS["Lin-Kerninghan_base_pr144_fixed_34567812.pdf"]
P(f"La mejor solución de la práctica en términos relativos se obtuvo en **PR144 con SHMM** (α = 1, β = 2, con "
  f"reinicialización, sin suavizado) y la semilla 34567812: coste **{es(best['longitud'], 2)}**, solo un "
  f"**{es(best['desv'], 2)} %** por encima del óptimo (58.537), en 10.000 iteraciones y 46 s. Es, con "
  f"diferencia, la mejor solución de las tres prácticas: la mejor de la Práctica 1 estaba un 18,30 % por "
  f"encima del óptimo (CH130, Búsqueda tabú) y la de la Práctica 2 un 78,2 % (CH130, AG OX2). Como "
  f"comprobación, se ha recalculado la longitud del recorrido a partir de las coordenadas y coincide con el "
  f"coste que informa la aplicación.")
figura("f8_mejor_solucion.png", "Figura 8. PR144, semilla 34567812. Izquierda: mejor solución de la práctica (SHMM). Derecha: "
       "solución de Lin-Kernighan con la misma semilla.")
P(f"**Significado teórico.** En el TSP euclídeo un recorrido óptimo no puede tener cruces de aristas: si dos "
  f"aristas se cortan, invertir el tramo entre ellas (un movimiento 2-opt) acorta el recorrido por la "
  f"desigualdad triangular. La solución de SHMM **no tiene ningún cruce** ({best['cruces']} cruces), frente a "
  f"los 4 de la mejor solución de la Práctica 1 y los 42 de la Práctica 2. No tener cruces es condición "
  f"necesaria pero no suficiente para ser óptimo, y el 0,95 % restante se debe al orden de visita dentro de "
  f"algunos bloques. La solución de Lin-Kernighan con la misma semilla tiene {lkb['cruces']} cruces y "
  f"un {es(lkb['desv'], 2)} % de desviación: recorre los bloques en un orden que obliga a cruzar la instancia, "
  f"un error global que la búsqueda local no corrige y que la construcción guiada por feromona sí evita.")
P("**Significado práctico.** Para la empresa UJACAR, esta ruta supone recorrer menos de un 1 % más que la ruta "
  "óptima, frente al 18 % de la mejor solución de la Práctica 1. El tiempo de cálculo, menos de un minuto para "
  "144 paradas, es compatible con replanificar la ruta a diario. Para rutas de mayor tamaño, o cuando el tiempo "
  "importa, Lin-Kernighan ofrece la mejor relación calidad/tiempo, y una combinación de ambos, con hormigas "
  "que construyen y una búsqueda local 2-opt o LK aplicada a cada recorrido, sería la mejora natural.")

# ============================================================ 8. CONCLUSIONES
H("8. Conclusiones", 1)
B("**α y β son el parámetro más influyente en los tres Sistemas de Hormigas.** α = 1, β = 2 es la mejor "
  "combinación en SCH (con diferencias significativas), en SHMP y en SHMM, donde es la mejor en los 48 casos "
  "comparables. Dar más peso a la heurística de distancia que a la feromona produce recorridos de partida "
  "mucho mejores.")
B("**Mejor SCH: α = 1, β = 2**, con la excepción de A280, donde funciona mejor α = 2, β = 1.")
B("**Mejor SHMP: α = 1, β = 2 sin reinicialización**, aunque la reinicialización no tiene efecto "
  "significativo en SHMP. Es el peor de los tres Sistemas de Hormigas.")
B("**Mejor SHMM: α = 1, β = 2, con reinicialización y sin suavizado**, prácticamente empatado con la versión "
  "con suavizado. La reinicialización mejora claramente el resultado (≈ 15 % en las instancias pequeñas) y el "
  "suavizado ayuda poco, y solo cuando no hay reinicialización.")
B("**Mejor algoritmo de la Práctica 3: Lin-Kernighan**, el mejor en media y con mucho menos tiempo, aunque sin "
  "diferencia significativa frente a SHMM, que gana con claridad en PR144.")
B("**Comparación global:** Lin-Kernighan gana los 12 bloques frente a la Búsqueda tabú (Práctica 1) y frente "
  "al AG (Práctica 2). El ranking global por desviación media es Lin-Kernighan, SHMM, SCH, Búsqueda tabú, "
  "SHMP, Búsqueda local, los AG y los constructivos. Los algoritmos que trabajan sobre aristas (feromona, "
  "k-opt) superan con claridad a los basados en intercambios de ciudades o en orden y posiciones.")
B("**El tamaño de la instancia, con un límite de tiempo fijo, es la principal limitación de los Sistemas de "
  "Hormigas:** en U1060 solo completan alrededor del 20 % de las iteraciones previstas.")

# ============================================================ 9. LOGS
H("9. Ficheros de registro (log)", 1)
P("Enlace al directorio con los informes de las 264 ejecuciones: [AÑADIR ENLACE DE GOOGLE DRIVE]", italic=True)

# ============================================================ ANEXO
salto()
H("Anexo A. Resultados detallados por instancia", 1)
P("Para cada instancia y configuración se muestra el coste final con cada semilla, la desviación media y típica "
  "(en % del óptimo), el tiempo medio (s) y las iteraciones medias. En negrita, la mejor configuración de la "
  "instancia por coste medio.")
for n_tab, (i, n) in enumerate(zip(INST, [130, 144, 280, 1060])):
    H(f"A.{n_tab + 1}. {UP[i]} (n = {es(n, 0)}, óptimo = {es(OPT[i], 0)})", 2)
    filas, neg = [], set()
    claves = [f"{a}|{c}" for a, cs in orden_algs for c in cs]
    mejor_k = min(claves, key=lambda k: R[k][i]["media"])
    for fi, k in enumerate(claves):
        a, c = k.split("|")
        d = R[k][i]
        nombre = "Lin-Kernighan" if a == "Lin-Kerninghan" else f"{a} {nombre_cfg(a, c)}"
        filas.append([nombre] + [es(x, 2) for x in d["costes"]] +
                     [es(d["desv_media"], 1), es(100 * d["desv_tip"] / OPT[i], 2),
                      es(d["tiempo"], 0), es(d["iters"], 0)])
        if k == mejor_k:
            neg.update((fi, j) for j in range(8))
    tabla(["Configuración", "s=12345678", "s=23456781", "s=34567812", "Desv. media", "Desv. típica",
           "Tiempo (s)", "Iter."], filas, [5.2, 1.9, 1.9, 1.9, 1.4, 1.4, 1.2, 1.2], tam=7, negritas=neg,
          pie_txt=f"Tabla A.{n_tab + 1}. Resultados detallados de {UP[i]}.")

# Pedir a Word que actualice los campos (índice) al abrir
settings = doc.settings.element
zoom = settings.find(qn("w:zoom"))
if zoom is not None and zoom.get(qn("w:percent")) is None:
    zoom.set(qn("w:percent"), "100")
uf = OxmlElement("w:updateFields"); uf.set(qn("w:val"), "true")
# updateFields va justo antes de estos elementos según el esquema
siguientes = ["w:hdrShapeDefaults", "w:footnotePr", "w:endnotePr", "w:compat", "w:docVars",
              "w:rsids", "m:mathPr", "w:attachedSchema", "w:themeFontLang", "w:clrSchemeMapping",
              "w:doNotIncludeSubdocsInStats", "w:doNotAutoCompressPictures", "w:forceUpgrade",
              "w:captions", "w:readModeInkLockDown", "w:smartTagType", "w:schemaLibrary",
              "w:shapeDefaults", "w:doNotEmbedSmartTags", "w:decimalSymbol", "w:listSeparator"]
ref = next((settings.find(qn(t)) for t in siguientes if settings.find(qn(t)) is not None), None)
if ref is not None:
    ref.addprevious(uf)
else:
    settings.append(uf)

doc.save(SALIDA)
print("Escrito", SALIDA)
