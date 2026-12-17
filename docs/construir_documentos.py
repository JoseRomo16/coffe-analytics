"""Genera las versiones Word (.docx) y PDF del informe técnico-ejecutivo a partir del Markdown.

    python docs/construir_documentos.py

Requisitos: pandoc y python-docx. El PDF se exporta con Microsoft Word (Windows); sin Word solo se genera el .docx.
La fuente de verdad es `docs/informe_segmentacion_paises.md`: no se edita el .docx a mano.
"""
import copy
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.run import Run

DOCS = Path(__file__).resolve().parent
FUENTE = DOCS / "informe_segmentacion_paises.md"
SALIDA_DOCX = DOCS / "informe_segmentacion_paises.docx"
SALIDA_PDF = DOCS / "informe_segmentacion_paises.pdf"

AZUL = "1A73E8"                # acento (kicker, llamadas); las tablas usan un azul muy tenue
AZUL_TENUE = "EEF3FB"          # fondo del encabezado de tabla
AZUL_LINEA = "A9C4F0"          # línea bajo el encabezado de tabla
LINEA = "E5E7EB"               # divisores y filas
NEGRO = "111827"               # títulos
GRIS_TEXTO = RGBColor(0x6B, 0x72, 0x80)
TEXTO_OSCURO = RGBColor(0x1F, 0x29, 0x37)
NOMBRE_CORTO = "Segmentación de países productores de café · coffe-analytics"
FUENTE_BASE = "Calibri"
ANCHO_UTIL_CM = 17.0          # A4 (21 cm) con márgenes de 2 cm


# ----------------------------------------------------------------- utilidades XML
def _sombrear(celda_o_parrafo_pr, relleno: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), relleno)
    celda_o_parrafo_pr.append(shd)


def _bordes_celda(celda, arriba=None, abajo=None):
    """Sin bordes verticales; solo líneas horizontales. Cada borde es (color, grosor) o None."""
    tc_pr = celda._tc.get_or_add_tcPr()
    bordes = OxmlElement("w:tcBorders")
    for lado, valor in (("top", arriba), ("left", None), ("bottom", abajo), ("right", None)):
        b = OxmlElement(f"w:{lado}")
        if valor is None:
            b.set(qn("w:val"), "nil")
        else:
            b.set(qn("w:val"), "single")
            b.set(qn("w:color"), valor[0])
            b.set(qn("w:sz"), str(valor[1]))
            b.set(qn("w:space"), "0")
        bordes.append(b)
    tc_pr.append(bordes)


def _margenes_celda(celda, arriba=45, lados=70):
    tc_pr = celda._tc.get_or_add_tcPr()
    m = OxmlElement("w:tcMar")
    for lado, v in (("top", arriba), ("left", lados), ("bottom", arriba), ("right", lados)):
        e = OxmlElement(f"w:{lado}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    tc_pr.append(m)


def _campo(parrafo, instruccion: str, tamano=None):
    """Inserta un campo de Word (PAGE, NUMPAGES, TOC...)."""
    run = parrafo.add_run()
    if tamano:
        run.font.size = Pt(tamano)
    for tipo, texto in (("begin", None), (None, instruccion), ("separate", None), (None, "1"), ("end", None)):
        if tipo:
            f = OxmlElement("w:fldChar")
            f.set(qn("w:fldCharType"), tipo)
            run._r.append(f)
        elif texto == instruccion:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = f" {instruccion} "
            run._r.append(it)
        else:
            t = OxmlElement("w:t")
            t.text = texto
            run._r.append(t)


def _borde_parrafo(parrafo, lado="bottom", color=AZUL, grosor=8, espacio=4):
    ppr = parrafo._p.get_or_add_pPr()
    b = OxmlElement("w:pBdr")
    e = OxmlElement(f"w:{lado}")
    e.set(qn("w:val"), "single")
    e.set(qn("w:sz"), str(grosor))
    e.set(qn("w:space"), str(espacio))
    e.set(qn("w:color"), color)
    b.append(e)
    ppr.append(b)


# ----------------------------------------------------------------- plantilla de estilos
def _plantilla(ruta: Path):
    ruta.write_bytes(subprocess.run(["pandoc", "--print-default-data-file", "reference.docx"],
                                    check=True, capture_output=True).stdout)
    d = Document(str(ruta))
    est = {s.name: s for s in d.styles}      # python-docx traduce "Heading 1" y no lo encuentra en la plantilla de pandoc

    def fuente(nombre, tam, negrita=None, color=None, cursiva=None, familia=FUENTE_BASE):
        try:
            s = est[nombre]
        except KeyError:
            return None
        s.font.name = familia
        rpr = s.element.get_or_add_rPr()
        rpr.get_or_add_rFonts().set(qn("w:eastAsia"), familia)
        s.font.size = Pt(tam)
        if negrita is not None:
            s.font.bold = negrita
        if cursiva is not None:
            s.font.italic = cursiva
        if color is not None:
            s.font.color.rgb = color
        return s

    for n in ("Normal", "Body Text", "First Paragraph", "Compact"):
        s = fuente(n, 10.5, color=TEXTO_OSCURO)
        if s is not None and n != "Compact":
            s.paragraph_format.space_after = Pt(6)
            s.paragraph_format.line_spacing = 1.12
    negro = RGBColor.from_string(NEGRO)
    h1 = fuente("Heading 1", 16, True, negro)
    h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(20), Pt(8)
    h1.paragraph_format.keep_with_next = True
    h2 = fuente("Heading 2", 12.5, True, negro)
    h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(14), Pt(5)
    h2.paragraph_format.keep_with_next = True
    h3 = fuente("Heading 3", 11, True, negro)
    h3.paragraph_format.space_before, h3.paragraph_format.space_after = Pt(10), Pt(4)
    h3.paragraph_format.keep_with_next = True
    fuente("Image Caption", 9, None, GRIS_TEXTO, False)
    fuente("Table Caption", 9, None, GRIS_TEXTO, False)
    fuente("Source Code", 9, familia="Consolas")
    fuente("Verbatim Char", 9.5, familia="Consolas")
    d.save(str(ruta))


# ----------------------------------------------------------------- posproceso del .docx
def _anchos_columnas(tabla, ncols):
    """Reparte el ancho según el largo del contenido de cada columna (con tope y mínimo)."""
    largos = [0] * ncols
    mayores = [0] * ncols
    for fila in tabla.rows:
        for i, c in enumerate(fila.cells[:ncols]):
            palabras = c.text.split()
            mayor = max((len(w) for w in palabras), default=0)
            largos[i] = max(largos[i], min(len(c.text), 60), min(mayor, 24))
            mayores[i] = max(mayores[i], mayor)
    # ancho mínimo: que la palabra más larga de cada columna no se parta (aprox. 0,2 cm por carácter a 8-9 pt)
    minimos = [min(m * 0.2 + 0.35, 4.0) for m in mayores]
    pesos = [max(largo, 6) ** 0.85 for largo in largos]
    libre = max(ANCHO_UTIL_CM - sum(minimos), 0.0)
    total = sum(pesos)
    anchos = [mn + libre * p / total for mn, p in zip(minimos, pesos, strict=True)]
    escala = ANCHO_UTIL_CM / sum(anchos)
    return [a * escala for a in anchos]


def _asegurar_cuadricula(tabla):
    """pandoc deja `<w:tblGrid/>` vacío en algunas tablas; python-docx entonces ve 0 columnas. Se reconstruye."""
    grid = tabla._tbl.tblGrid
    if grid.findall(qn("w:gridCol")):
        return
    for _ in tabla._tbl.tr_lst[0].tc_lst:
        grid.append(OxmlElement("w:gridCol"))


def _formatear_tabla(tabla):
    _asegurar_cuadricula(tabla)
    ncols = len(tabla.columns)
    tam = 9.5 if ncols <= 3 else 9 if ncols <= 5 else 8.5 if ncols <= 7 else 7.5
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabla.autofit = False
    tbl_pr = tabla._tbl.tblPr
    for h in tbl_pr.findall(qn("w:tblLayout")):
        tbl_pr.remove(h)
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tbl_pr.append(lay)
    anchos = _anchos_columnas(tabla, ncols)
    for h in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(h)
    w = OxmlElement("w:tblW")
    w.set(qn("w:w"), str(int(ANCHO_UTIL_CM / 2.54 * 1440)))
    w.set(qn("w:type"), "dxa")
    tbl_pr.append(w)
    grid = tabla._tbl.tblGrid
    for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(anchos[i] / 2.54 * 1440)))
    numericas = _columnas_numericas(tabla, ncols)
    ultima = len(tabla.rows) - 1
    for r_i, fila in enumerate(tabla.rows):
        trpr = fila._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        if r_i == 0:
            trpr.append(OxmlElement("w:tblHeader"))
        for i, c in enumerate(fila.cells):
            c.width = Cm(anchos[i])
            if r_i == 0:
                _bordes_celda(c, arriba=(AZUL_LINEA, 6), abajo=(AZUL_LINEA, 6))
                _sombrear(c._tc.get_or_add_tcPr(), AZUL_TENUE)
            elif r_i == ultima:
                _bordes_celda(c, abajo=("6B7280", 8))
            else:
                _bordes_celda(c, abajo=(LINEA, 4))
            _margenes_celda(c)
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if numericas[i] else WD_ALIGN_PARAGRAPH.LEFT
                for run in p.runs:
                    run.font.size = Pt(tam)
                    run.font.color.rgb = TEXTO_OSCURO
                    if r_i == 0:
                        run.font.bold = True


_NUMERO = re.compile(r"^[\s\d.,+\-−–—%()·/<>≈≤≥]*$")


def _columnas_numericas(tabla, ncols):
    """Regla única: una columna es numérica si casi todas sus celdas de cuerpo son cifras, porcentajes o guiones.
    Las numéricas van alineadas a la derecha (también su encabezado); el resto, a la izquierda."""
    res = []
    for i in range(ncols):
        celdas = [f.cells[i].text.strip() for f in tabla.rows[1:]]
        celdas = [t for t in celdas if t]
        num = sum(1 for t in celdas if re.search(r"\d|^—$", t) and _NUMERO.match(t.replace("**", "")))
        res.append(i > 0 and len(celdas) > 0 and num / len(celdas) >= 0.8)
    return res


# títulos de tabla y de figura (el .md fuente no se toca: se insertan al construir)
TITULOS_TABLA = [
    "Resumen de los tres segmentos, acción recomendada y KPI",
    "Dónde está el código de cada etapa",
    "Valores nulos por variable",
    "Variables que entran al clustering y su transformación",
    "VIF con las siete variables y al agregar el área cosechada",
    "Estadísticos descriptivos, antes y después de transformar",
    "Métricas de evaluación según el número de clusters (k)",
    "Alternativas al K-means: GMM, Ward y DBSCAN",
    "Pruebas de estabilidad de la solución",
    "Perfil comparativo de los segmentos (medianas)",
    "Robustez ante cambios de muestra, umbral y variables",
    "Regla de asignación de un país nuevo a un segmento",
    "Plan de acción por segmento",
    "Priorización cualitativa: impacto frente a esfuerzo",
    "Reparto ilustrativo de 100 unidades de esfuerzo según tres reglas",
    "Hoja de ruta a 30, 60 y 90 días",
    "Pruebas de diferencia entre segmentos (Kruskal-Wallis)",
    "Gráficos clave y lo que muestra cada uno",
]
# número de figura -> (título-conclusión, frase de lectura); solo afirma lo que el informe ya documenta
FIGURAS = {
    1: ("Ninguna métrica señala un número de clusters claro",
        "la silueta queda entre 0,17 y 0,20, siempre bajo el umbral de 0,25, y k = 3 (naranja) se elige por tamaño "
        "mínimo de cluster y estabilidad, no por un óptimo estadístico."),
    2: ("Colombia, Honduras, Guatemala y Perú caen juntos en el segmento de mayor escala",
        "los cuatro países de interés quedan agrupados en la misma nube; los dos componentes explican solo 29,5 % y "
        "25,4 % de la varianza, así que la distancia en el plano es una aproximación."),
    3: ("Escala, orientación exportadora y tendencia son lo que separa a los segmentos",
        "el segmento de consumo interno exporta 12 % frente a 93-95 % en los demás, y el de mayor escala produce una "
        "mediana de 364.126 t frente a unas 46.000-52.000 t."),
    4: ("9 de 31 países tienen una estabilidad inferior a 0,70 y deben tratarse como dudosos",
        "los cuatro países de interés (►) tienen estabilidad de 0,82 a 0,88, mientras que CHN (0,39) es el menos estable."),
}


def _preparar_markdown(cuerpo: str) -> str:
    """Inserta «Tabla N. título» sobre cada tabla y sustituye los pies de figura por título-conclusión + «Lectura»."""
    lineas, salida, n = cuerpo.split("\n"), [], 0
    for i, linea in enumerate(lineas):
        if linea.startswith("|") and (i == 0 or not lineas[i - 1].startswith("|")):
            n += 1
            titulo = f"**Tabla {n}. {TITULOS_TABLA[n - 1]}**" if n <= len(TITULOS_TABLA) else None
            # si la tabla viene precedida de una nota en cursiva, el título va antes de la nota
            pos = len(salida)
            while pos > 0 and salida[pos - 1].strip() == "":
                pos -= 1
            if pos > 0 and re.fullmatch(r"\*[^*].*\*", salida[pos - 1].strip()) and not salida[pos - 1].startswith("*Lectura"):
                pos -= 1
            salida[pos:pos] = ["", titulo, ""] if titulo else []
        salida.append(linea)
    if n != len(TITULOS_TABLA):
        sys.exit(f"El .md tiene {n} tablas y hay {len(TITULOS_TABLA)} títulos: actualiza TITULOS_TABLA.")
    texto = re.sub(r"(?m)^---\s*$", "", "\n".join(salida))      # las reglas horizontales del .md sobran: ya hay encabezados

    def figura(m):
        num = int(m.group(1))
        titulo, lectura = FIGURAS[num]
        return f"**{titulo}**\n\n![Figura {num}. Lectura: {lectura}]({m.group(2)})"

    texto, k = re.subn(r"!\[Figura (\d+)\.[^\]]*\]\(([^)]+)\)", figura, texto)
    if k != len(FIGURAS):
        sys.exit("Cambió el número de figuras del .md: actualiza FIGURAS.")
    return texto


def _ajustar_imagenes(doc):
    for forma in doc.inline_shapes:
        ratio = forma.height / forma.width
        ancho = min(Cm(15.5), forma.width)
        # los gráficos altos (estabilidad por país) se limitan en alto para no ocupar más de media página
        alto_max = Cm(14.5)
        if ancho * ratio > alto_max:
            ancho = int(alto_max / ratio)
        forma.width, forma.height = int(ancho), int(ancho * ratio)
    for p in doc.paragraphs:
        if p._p.xpath(".//pic:pic"):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
        elif p.style.name == "Image Caption":
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            _prefijo_en_negrita(p, re.match(r"Figura \d+\.", p.text).group(0))
            p.paragraph_format.space_after = Pt(10)


def _prefijo_en_negrita(p, prefijo):
    """Separa el primer run en «prefijo» (negrita) + resto, conservando el formato del run."""
    for r in p.runs:
        if r.text.startswith(prefijo):
            nuevo = copy.deepcopy(r._r)
            r._r.addprevious(nuevo)
            n = Run(nuevo, p)
            n.text = prefijo
            n.font.bold = True
            r.text = r.text[len(prefijo):]
            return


def _estilizar_titulos_y_notas(doc):
    """Títulos «Tabla N.» / conclusión de figura (negrita, pegados a lo que describen), notas y lecturas."""
    titulos_fig = {t for t, _ in FIGURAS.values()}
    cuerpo = doc.element.body
    for p in doc.paragraphs:
        t = p.text.strip()
        if re.match(r"Tabla \d+\.", t) or t in titulos_fig:
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            for r in p.runs:
                r.font.bold, r.font.size = True, Pt(10)
                r.font.color.rgb = RGBColor.from_string(NEGRO)
        elif t.startswith("Lectura:"):
            _borde_parrafo(p, "left", AZUL, 12, 6)
            p.paragraph_format.left_indent = Cm(0.25)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(9)
            for r in p.runs:
                r.font.size, r.font.italic = Pt(9.5), False
            _prefijo_en_negrita(p, "Lectura:")
        elif t.startswith(("Notas:", "Pendiente (no se probó)")):
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            for r in p.runs:
                r.font.size, r.font.italic = Pt(8.5), False
                r.font.color.rgb = GRIS_TEXTO
    # lo que va justo antes de una tabla (título, nota) no se separa de ella
    for tbl in cuerpo.iterchildren(qn("w:tbl")):
        prev = tbl.getprevious()
        if prev is not None and prev.tag == qn("w:p"):
            ppr = prev.get_or_add_pPr()
            if ppr.find(qn("w:keepNext")) is None:
                ppr.append(OxmlElement("w:keepNext"))
    # notas en cursiva previas a una tabla: pequeñas y grises, como las notas al pie
    for p in doc.paragraphs:
        nxt = p._p.getnext()
        if (p.runs and all(r.italic for r in p.runs) and nxt is not None and nxt.tag == qn("w:tbl")
                and not p.text.startswith("Lectura")):
            for r in p.runs:
                r.font.size, r.font.italic = Pt(9), False
                r.font.color.rgb = GRIS_TEXTO
    # las tablas cortas no se parten entre páginas
    for tabla in doc.tables:
        sig = tabla._tbl.getnext()
        pegada = sig is not None and sig.tag == qn("w:p") and "".join(sig.itertext()).strip().startswith(
            ("Notas:", "Lectura:", "Pendiente (no se probó)"))      # la nota o lectura no queda sola en otra página
        if len(tabla.rows) <= 14:
            for fila in (tabla.rows if pegada else tabla.rows[:-1]):
                for c in fila.cells:
                    for p in c.paragraphs:
                        p.paragraph_format.keep_with_next = True
    # los bloques de código tampoco
    codigo = [p for p in doc.paragraphs if p.style.name == "Source Code"]
    for p in codigo[:-1]:
        p.paragraph_format.keep_with_next = True
    # el anexo arranca en página nueva
    for p in doc.paragraphs:
        if p.style.name == "Heading 1" and p.text.strip() == "Anexo técnico":
            p.paragraph_format.page_break_before = True


def _inicio_de_pagina_1(doc):
    """Sin portada ni índice: kicker, título orientado a negocio, metadatos en una línea y divisor sutil."""
    cuerpo = doc.element.body
    primero = cuerpo[0]

    def nuevo(texto, tam, negrita=False, color=None, antes=0, despues=4, espaciado=None):
        p = doc.add_paragraph()
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(antes), Pt(despues)
        r = p.add_run(texto)
        r.font.size, r.font.bold, r.font.name = Pt(tam), negrita, FUENTE_BASE
        r.font.color.rgb = color
        if espaciado:
            sp = OxmlElement("w:spacing")
            sp.set(qn("w:val"), str(espaciado))
            r._r.get_or_add_rPr().append(sp)
        cuerpo.remove(p._p)
        primero.addprevious(p._p)
        return p

    nuevo("INFORME TÉCNICO-EJECUTIVO · COFFE-ANALYTICS", 9, True, RGBColor.from_string(AZUL), despues=6, espaciado=20)
    nuevo("Tres perfiles de países productores de café para decidir dónde concentrar el esfuerzo", 24, True,
          RGBColor.from_string(NEGRO), despues=6)
    nuevo("Segmentación K-Means de 31 países con datos oficiales de FAOSTAT y USDA", 12, False, GRIS_TEXTO, despues=6)
    meta = nuevo("coffe-analytics · Fase 3 · Diciembre de 2026 · github.com/JoseRomo16/coffe-analytics", 9, False,
                 GRIS_TEXTO, despues=10)
    _borde_parrafo(meta, "bottom", LINEA, 6, 8)


def _encabezado_pie(doc):
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
    sec.different_first_page_header_footer = False
    f = sec.footer.paragraphs[0]
    f.text = ""
    f.alignment = WD_ALIGN_PARAGRAPH.LEFT
    ppr = f._p.get_or_add_pPr()
    tabs = OxmlElement("w:tabs")
    for pos in ("4680", "9360"):                       # tabuladores heredados del estilo «Footer»
        t = OxmlElement("w:tab")
        t.set(qn("w:val"), "clear")
        t.set(qn("w:pos"), pos)
        tabs.append(t)
    t = OxmlElement("w:tab")
    t.set(qn("w:val"), "right")
    t.set(qn("w:pos"), str(int(ANCHO_UTIL_CM / 2.54 * 1440)))
    tabs.append(t)
    ppr.append(tabs)
    _borde_parrafo(f, "top", LINEA, 4, 6)
    r = f.add_run(NOMBRE_CORTO + "\t")
    r.font.size, r.font.color.rgb = Pt(8.5), GRIS_TEXTO
    _campo(f, "PAGE", 8.5)


def construir_docx():
    texto = FUENTE.read_text(encoding="utf-8")
    # el encabezado se arma aparte: se quitan el título, el subtítulo y la primera línea horizontal
    cuerpo = re.sub(r"\A# .*?\n\n\*\*Informe.*?\n\n---\n", "", texto, count=1, flags=re.S)
    # pandoc exige una línea en blanco antes de una lista (GitHub no): se agrega para que no salgan en un solo párrafo
    cuerpo = re.sub(r"(?m)^(?![-*] |\d+\. |\s*$)(.+)\n(?=(?:[-*] |\d+\. ))", r"\1\n\n", cuerpo)
    cuerpo = _preparar_markdown(cuerpo)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        md = tmp / "cuerpo.md"
        md.write_text(cuerpo, encoding="utf-8")
        ref = tmp / "ref.docx"
        _plantilla(ref)
        sin_estilo = tmp / "base.docx"
        subprocess.run(["pandoc", str(md), "-f", "markdown+pipe_tables+yaml_metadata_block", "-o", str(sin_estilo),
                        "--reference-doc", str(ref), f"--resource-path={DOCS}", "--wrap=none",
                        "--shift-heading-level-by=-1"], check=True)
        doc = Document(str(sin_estilo))
    _encabezado_pie(doc)
    for t in doc.tables:
        _formatear_tabla(t)
    _ajustar_imagenes(doc)
    _estilizar_titulos_y_notas(doc)
    _inicio_de_pagina_1(doc)
    doc.core_properties.title = "Tres perfiles de países productores de café: segmentación con K-Means"
    doc.core_properties.author = "coffe-analytics"
    doc.core_properties.language = "es-CO"
    doc.save(str(SALIDA_DOCX))
    print(f"Word: {SALIDA_DOCX.name} ({SALIDA_DOCX.stat().st_size / 1024:.0f} KB)")


def exportar_pdf_con_word():
    """Abre el .docx en Word, actualiza los números de página, y exporta el PDF."""
    ps = f"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {{
  $d = $w.Documents.Open('{SALIDA_DOCX}')
  $d.Repaginate()
  $d.Fields.Update() | Out-Null
  $d.Save()
  $d.ExportAsFixedFormat('{SALIDA_PDF}', 17)
  Write-Output ("paginas: " + $d.ComputeStatistics(2))
  $d.Close(0)
}} finally {{ $w.Quit() }}
"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    if r.returncode != 0 or not SALIDA_PDF.exists():
        print("No se pudo exportar el PDF con Word:", (r.stderr or r.stdout).strip()[:300])
        return
    print(f"PDF: {SALIDA_PDF.name} ({SALIDA_PDF.stat().st_size / 1024:.0f} KB) · {r.stdout.strip()}")


if __name__ == "__main__":
    construir_docx()
    if sys.platform == "win32":
        exportar_pdf_con_word()
    else:
        print("PDF omitido: requiere Microsoft Word (Windows).")
