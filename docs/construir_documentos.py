"""Genera las versiones Word (.docx) y PDF del informe técnico-ejecutivo a partir del Markdown.

    python docs/construir_documentos.py

Requisitos: pandoc y python-docx. El PDF se exporta con Microsoft Word (Windows); sin Word solo se genera el .docx.
La fuente de verdad es `docs/informe_segmentacion_paises.md`: no se edita el .docx a mano.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

DOCS = Path(__file__).resolve().parent
FUENTE = DOCS / "informe_segmentacion_paises.md"
SALIDA_DOCX = DOCS / "informe_segmentacion_paises.docx"
SALIDA_PDF = DOCS / "informe_segmentacion_paises.pdf"

AZUL = "1F3A5F"
GRIS_TEXTO = RGBColor(0x59, 0x59, 0x59)
FUENTE_BASE = "Calibri"
ANCHO_UTIL_CM = 17.0          # A4 (21 cm) con márgenes de 2 cm


# ----------------------------------------------------------------- utilidades XML
def _sombrear(celda_o_parrafo_pr, relleno: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), relleno)
    celda_o_parrafo_pr.append(shd)


def _bordes_celda(celda, color="BFC7D1", grosor=4):
    tc_pr = celda._tc.get_or_add_tcPr()
    bordes = OxmlElement("w:tcBorders")
    for lado in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{lado}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), str(grosor))
        b.set(qn("w:color"), color)
        bordes.append(b)
    tc_pr.append(bordes)


def _margenes_celda(celda, arriba=40, lados=70):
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
        s = fuente(n, 10.5)
        if s is not None and n != "Compact":
            s.paragraph_format.space_after = Pt(6)
            s.paragraph_format.line_spacing = 1.12
    azul = RGBColor.from_string(AZUL)
    h1 = fuente("Heading 1", 17, True, azul)
    h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(20), Pt(8)
    h1.paragraph_format.keep_with_next = True
    h2 = fuente("Heading 2", 13, True, azul)
    h2.paragraph_format.space_before, h2.paragraph_format.space_after = Pt(14), Pt(5)
    h2.paragraph_format.keep_with_next = True
    h3 = fuente("Heading 3", 11, True, RGBColor(0x33, 0x33, 0x33))
    h3.paragraph_format.space_before, h3.paragraph_format.space_after = Pt(10), Pt(4)
    h3.paragraph_format.keep_with_next = True
    fuente("Image Caption", 9, None, GRIS_TEXTO, True)
    fuente("Table Caption", 9, None, GRIS_TEXTO, True)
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
    for r_i, fila in enumerate(tabla.rows):
        trpr = fila._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        trpr.append(cs)
        if r_i == 0:
            th = OxmlElement("w:tblHeader")
            trpr.append(th)
        for i, c in enumerate(fila.cells):
            c.width = Cm(anchos[i])
            _bordes_celda(c)
            tc_pr = c._tc.get_or_add_tcPr()
            if r_i == 0:
                _sombrear(tc_pr, AZUL)
            elif r_i % 2 == 0:
                _sombrear(tc_pr, "F4F6F9")
            _margenes_celda(c)
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                for run in p.runs:
                    run.font.size = Pt(tam)
                    if r_i == 0:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)


def _ajustar_imagenes(doc):
    for forma in doc.inline_shapes:
        ratio = forma.height / forma.width
        ancho = min(Cm(ANCHO_UTIL_CM), forma.width)
        # los gráficos altos (estabilidad por país) se limitan en alto para no ocupar más de una página
        alto_max = Cm(20)
        if ancho * ratio > alto_max:
            ancho = int(alto_max / ratio)
        forma.width, forma.height = int(ancho), int(ancho * ratio)
    for p in doc.paragraphs:
        if p._p.xpath(".//pic:pic"):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
        elif p.style.name == "Image Caption":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def _destacar_lecturas(doc):
    """Los párrafos «Lectura: …» y «Notas: …» se resaltan como llamadas al margen, para que el mensaje se encuentre."""
    for p in doc.paragraphs:
        t = p.text.strip()
        if t.startswith(("Lectura:", "Notas:", "Pendiente (no se probó)")):
            ppr = p._p.get_or_add_pPr()
            _sombrear(ppr, "EEF3F9" if t.startswith("Lectura") else "F7F7F7")
            _borde_parrafo(p, "left", AZUL if t.startswith("Lectura") else "A6A6A6", 18, 6)
            p.paragraph_format.left_indent = Cm(0.2)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(8)
            for r in p.runs:
                r.font.size = Pt(9.5)


def _portada_e_indice(doc):
    cuerpo = doc.element.body
    primero = cuerpo[0]

    def nuevo(texto="", tam=11, negrita=False, color=None, alinea=WD_ALIGN_PARAGRAPH.LEFT, antes=0, despues=6, cursiva=False):
        p = doc.add_paragraph()
        p.alignment = alinea
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(antes), Pt(despues)
        if texto:
            r = p.add_run(texto)
            r.font.size, r.font.bold, r.font.italic = Pt(tam), negrita, cursiva
            r.font.name = FUENTE_BASE
            if color is not None:
                r.font.color.rgb = color
        cuerpo.remove(p._p)
        primero.addprevious(p._p)
        return p

    azul = RGBColor.from_string(AZUL)
    nuevo("", antes=90)
    nuevo("INFORME TÉCNICO-EJECUTIVO", 11, True, GRIS_TEXTO, despues=10)
    t = nuevo("Segmentación de países productores de café con K-Means", 30, True, azul, despues=10)
    _borde_parrafo(t, "bottom", AZUL, 18, 10)
    nuevo("Tipología de 31 países a partir de datos oficiales de FAOSTAT y USDA, con medidas de estabilidad, "
          "robustez y límites del modelo", 13, False, GRIS_TEXTO, antes=14, despues=60)
    for etiqueta, valor in (("Proyecto", "coffe-analytics · fase 3"), ("Datos al", "17 de diciembre de 2026"),
                            ("Fuentes", "FAOSTAT (vía Our World in Data) y USDA FAS PSD"),
                            ("Código", "github.com/JoseRomo16/coffe-analytics")):
        p = nuevo("", despues=3)
        r1 = p.add_run(f"{etiqueta}:  ")
        r1.font.bold, r1.font.size, r1.font.color.rgb = True, Pt(10.5), azul
        r2 = p.add_run(valor)
        r2.font.size = Pt(10.5)
    salto = nuevo("")
    salto.add_run().add_break(WD_BREAK.PAGE)

    nuevo("Contenido", 17, True, azul, despues=10)
    toc = nuevo("")
    _campo(toc, 'TOC \\o "1-2" \\h \\z \\u')
    salto2 = nuevo("")
    salto2.add_run().add_break(WD_BREAK.PAGE)


def _encabezado_pie(doc):
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.0)
    sec.different_first_page_header_footer = True      # la portada va sin encabezado ni pie
    h = sec.header.paragraphs[0]
    h.text = ""
    r = h.add_run("Segmentación de países productores de café con K-Means")
    r.font.size, r.font.color.rgb = Pt(8.5), GRIS_TEXTO
    _borde_parrafo(h, "bottom", "BFC7D1", 4, 4)
    f = sec.footer.paragraphs[0]
    f.text = ""
    f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = f.add_run("Página ")
    r.font.size, r.font.color.rgb = Pt(8.5), GRIS_TEXTO
    _campo(f, "PAGE", 8.5)
    r = f.add_run(" de ")
    r.font.size, r.font.color.rgb = Pt(8.5), GRIS_TEXTO
    _campo(f, "NUMPAGES", 8.5)


def construir_docx():
    texto = FUENTE.read_text(encoding="utf-8")
    # la portada se arma aparte: se quitan el título, el subtítulo y la primera línea horizontal
    cuerpo = re.sub(r"\A# .*?\n\n\*\*Informe.*?\n\n---\n", "", texto, count=1, flags=re.S)
    # pandoc exige una línea en blanco antes de una lista (GitHub no): se agrega para que no salgan en un solo párrafo
    cuerpo = re.sub(r"(?m)^(?![-*] |\d+\. |\s*$)(.+)\n(?=(?:[-*] |\d+\. ))", r"\1\n\n", cuerpo)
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
    _destacar_lecturas(doc)
    _portada_e_indice(doc)
    doc.core_properties.title = "Segmentación de países productores de café con K-Means"
    doc.core_properties.author = "coffe-analytics"
    doc.core_properties.language = "es-CO"
    doc.save(str(SALIDA_DOCX))
    print(f"Word: {SALIDA_DOCX.name} ({SALIDA_DOCX.stat().st_size / 1024:.0f} KB)")


def exportar_pdf_con_word():
    """Abre el .docx en Word, actualiza el índice y los números de página, y exporta el PDF."""
    ps = f"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {{
  $d = $w.Documents.Open('{SALIDA_DOCX}')
  $d.Repaginate()
  foreach ($t in $d.TablesOfContents) {{ $t.Update() }}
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
