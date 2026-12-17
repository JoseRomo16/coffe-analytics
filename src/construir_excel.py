"""Construye parte_a_excel/control_calidad_encuestas.xlsx con FÓRMULAS (no valores pegados).

Las reglas son las mismas de src/qc/config.py, así el Excel y Python deben cuadrar.
Uso:  python src/construir_excel.py
"""
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.comments import Comment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.formula import ArrayFormula

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from qc import config as C  # noqa: E402

ORIGEN = RAIZ / "data/raw/base_encuestas_cafe.xlsx"
DESTINO = RAIZ / "parte_a_excel/control_calidad_encuestas.xlsx"
PY_IND = RAIZ / "outputs/indicadores_por_region.csv"
PY_REGLAS = RAIZ / "outputs/tabla_reglas.csv"

# ------------------------------------------------------------------ estilos
F = "Arial"
FONT, BOLD = Font(name=F, size=10), Font(name=F, size=10, bold=True)
TITULO = Font(name=F, size=14, bold=True)
NOTA = Font(name=F, size=9, italic=True, color="666666")
INPUT = Font(name=F, size=10, color="0000FF")
HDR_RAW = PatternFill("solid", fgColor="D9D9D9")
HDR_STD = PatternFill("solid", fgColor="DDEBF7")
HDR_EXC = PatternFill("solid", fgColor="F8CBAD")
HDR_INV = PatternFill("solid", fgColor="FCE4D6")
HDR_REV = PatternFill("solid", fgColor="FFF2CC")
HDR_COR = PatternFill("solid", fgColor="E2EFDA")
HDR_OUT = PatternFill("solid", fgColor="BDD7EE")
ROJO, NARANJA = PatternFill("solid", fgColor="F4B084"), PatternFill("solid", fgColor="FCE4D6")
AMARILLO, VERDE = PatternFill("solid", fgColor="FFE699"), PatternFill("solid", fgColor="C6EFCE")
AZUL_CLARO = PatternFill("solid", fgColor="DDEBF7")
LINEA = Border(bottom=Side(style="thin", color="999999"))


def encabezado(ws, fila, valores, fill=HDR_OUT):
    for j, v in enumerate(valores, 1):
        c = ws.cell(fila, j, v)
        c.font, c.fill, c.border = BOLD, fill, LINEA
        c.alignment = Alignment(wrap_text=True, vertical="top")


def anchos(ws, dic):
    for col, w in dic.items():
        ws.column_dimensions[col].width = w


# ------------------------------------------------------------------ datos de origen
wb_src = openpyxl.load_workbook(ORIGEN)
src = wb_src["encuestas"]
RAW_HDR = [c.value for c in src[1]]
RAW = [list(r) for r in src.iter_rows(min_row=2, values_only=True)]
N = len(RAW)
U = N + 1                       # última fila de datos
COL = {h: get_column_letter(i + 1) for i, h in enumerate(RAW_HDR)}   # survey_id -> A ...

# ------------------------------------------------------------------ parámetros
PARAMS = [
    ("fecha_inicio", pd.Timestamp(C.FECHA_INICIO).to_pydatetime(), "Inicio del operativo de campo", "yyyy-mm-dd"),
    ("fecha_fin", pd.Timestamp(C.FECHA_FIN).to_pydatetime(), "Fin del operativo de campo", "yyyy-mm-dd"),
    ("duracion_min", C.DURACION_MIN_CONFIABLE, "Minutos: por debajo se excluye", "0"),
    ("rend_max", C.RENDIMIENTO_MAX_KG_HA, "kg pergamino/ha máximo creíble", "#,##0"),
    ("kg_carga", C.KG_POR_UNIDAD["carga"], "kg por carga", "0.0"),
    ("kg_arroba", C.KG_POR_UNIDAD["arroba"], "kg por arroba", "0.0"),
    ("umbral_precio_carga", C.UMBRAL_PRECIO_POR_CARGA_COP, "COP/kg por encima = precio por carga", "#,##0"),
    ("edad_min", C.EDAD_MIN, "Edad mínima plausible", "0"),
    ("edad_max", C.EDAD_MAX, "Edad máxima plausible", "0"),
    ("sosp_gps_km", C.SOSP_DESV_GPS_KM, "Encuestador sospechoso: desv. GPS < (km)", "0.0"),
    ("sosp_dur", C.SOSP_DESV_DURACION_MIN, "Encuestador sospechoso: desv. duración < (min)", "0.0"),
    ("sosp_sombra", C.SOSP_DESV_SOMBRA, "Encuestador sospechoso: desv. árboles de sombra <", "0.0"),
]
PREF = {k: f"parametros!$B${i + 2}" for i, (k, *_ ) in enumerate(PARAMS)}

# ------------------------------------------------------------------ columnas calculadas de `qc`
REG = {r.codigo: r for r in C.REGLAS}
lbl = lambda cod: REG[cod].etiqueta.replace('"', "'")

# (nombre, plantilla, formato, grupo). {x} = celda de la columna x en la misma fila;
# [x] = rango completo absoluto de la columna x; <p> = parámetro.
CALC = [
    # --- estandarización
    ("region_std", '=IFERROR(VLOOKUP(LOWER(TRIM({region})),mapa_regiones!$A$2:$B$11,2,FALSE),"SIN MAPEO")', None, "std"),
    ("consentimiento_1", '=IF(TRIM({consentimiento}&"")="","",IFERROR(VLOOKUP(LOWER(TRIM({consentimiento}&"")),mapa_si_no!$A$2:$B$7,2,FALSE),"SIN MAPEO"))', "0", "std"),
    ("usa_fertilizante_1", '=IF(TRIM({usa_fertilizante}&"")="","",IFERROR(VLOOKUP(LOWER(TRIM({usa_fertilizante}&"")),mapa_si_no!$A$2:$B$7,2,FALSE),"SIN MAPEO"))', "0", "std"),
    ("usa_pesticidas_1", '=IF(TRIM({usa_pesticidas}&"")="","",IFERROR(VLOOKUP(LOWER(TRIM({usa_pesticidas}&"")),mapa_si_no!$A$2:$B$7,2,FALSE),"SIN MAPEO"))', "0", "std"),
    ("menores_cosecha_1", '=IF(TRIM({menores_trabajan_cosecha}&"")="","",IFERROR(VLOOKUP(LOWER(TRIM({menores_trabajan_cosecha}&"")),mapa_si_no!$A$2:$B$7,2,FALSE),"SIN MAPEO"))', "0", "std"),
    ("area_finca_num", '=IF({area_finca_ha}&""="","",IF(ISNUMBER({area_finca_ha}),{area_finca_ha},VALUE(LEFT({area_finca_ha},FIND(",",{area_finca_ha})-1))+VALUE(MID({area_finca_ha},FIND(",",{area_finca_ha})+1,9))/10^LEN(MID({area_finca_ha},FIND(",",{area_finca_ha})+1,9))))', "0.00", "std"),
    ("produccion_kg_bruta", '={produccion}*IF({unidad_produccion}="carga",<kg_carga>,IF({unidad_produccion}="arroba",<kg_arroba>,1))', "#,##0.0", "std"),
    ("precio_local_kg", '=IF({precio_local_por_kg}&""="","",IF({f_precio_por_carga},{precio_local_por_kg}/<kg_carga>,{precio_local_por_kg}))', "#,##0.00", "std"),
    ("precio_usd_kg", '=IF({precio_local_kg}="","",{precio_local_kg}/VLOOKUP({moneda},tasas_cambio!$A$2:$B$5,2,FALSE))', "0.00", "std"),
    ("fecha", '=DATE(VALUE(LEFT({fecha_encuesta},4)),VALUE(MID({fecha_encuesta},6,2)),VALUE(RIGHT({fecha_encuesta},2)))', "yyyy-mm-dd", "std"),
    ("duracion_min", '=ROUND((TIMEVALUE({hora_fin})-TIMEVALUE({hora_inicio}))*1440,1)', "0", "std"),
    # --- EXCLUIR
    ("f_duplicado_exacto", "=SUMPRODUCT(--({clave_fila@1}:{clave_fila@prev}={clave_fila}))>0", None, "EXCLUIR"),
    ("f_id_conflicto", "=AND(NOT({f_duplicado_exacto}),COUNTIFS([survey_id],{survey_id},[f_duplicado_exacto],FALSE)>1)", None, "EXCLUIR"),
    ("f_sin_consentimiento", "=NOT({consentimiento_1}=1)", None, "EXCLUIR"),
    ("f_rechazada_supervisor", '=LOWER(TRIM({estado_supervisor}))="rechazada"', None, "EXCLUIR"),
    ("f_fuera_muestra", "=COUNTIFS(muestra!$A$2:$A$1000,{productor_id},muestra!$B$2:$B$1000,{region_std})=0", None, "EXCLUIR"),
    ("f_fecha_fuera_ventana", "=OR({fecha}<<fecha_inicio>,{fecha}><fecha_fin>)", None, "EXCLUIR"),
    ("f_fin_antes_inicio", "={duracion_min}<0", None, "EXCLUIR"),
    ("f_duracion_corta", "=AND({duracion_min}>=0,{duracion_min}<<duracion_min>)", None, "EXCLUIR"),
    ("f_encuestador_sospechoso", "=INDEX(por_encuestador!$J$2:$J$30,MATCH({enumerator_id},por_encuestador!$A$2:$A$30,0))=TRUE", None, "EXCLUIR"),
    # --- INVALIDO
    ("f_area_cafe_mayor_finca", "=AND(ISNUMBER({area_finca_num}),{area_cafe_ha}>{area_finca_num})", None, "INVALIDO"),
    ("f_produccion_negativa", "={produccion_kg_bruta}<0", None, "INVALIDO"),
    ("rendimiento_bruto", '=IFERROR(IF(OR({area_cafe_valida}="",{f_produccion_negativa}),"",{produccion_kg_bruta}/{area_cafe_valida}),"")', "#,##0", "INVALIDO"),
    ("f_rendimiento_imposible", "=AND(ISNUMBER({rendimiento_bruto}),N({rendimiento_bruto})><rend_max>)", None, "INVALIDO"),
    ("f_edad_imposible", "=OR({edad_productor}<<edad_min>,{edad_productor}><edad_max>)", None, "INVALIDO"),
    # --- REVISAR
    ("f_gps_fuera_region", "=IFERROR(NOT(AND({gps_lat}>=INDEX(limites_gps!$C$2:$C$7,MATCH({region_std},limites_gps!$A$2:$A$7,0)),{gps_lat}<=INDEX(limites_gps!$D$2:$D$7,MATCH({region_std},limites_gps!$A$2:$A$7,0)),{gps_lon}>=INDEX(limites_gps!$E$2:$E$7,MATCH({region_std},limites_gps!$A$2:$A$7,0)),{gps_lon}<=INDEX(limites_gps!$F$2:$F$7,MATCH({region_std},limites_gps!$A$2:$A$7,0)))),TRUE)", None, "REVISAR"),
    ("f_menores_inconsistente", "=AND({menores_cosecha_1}=1,{menores_en_hogar}=0)", None, "REVISAR"),
    ("f_valor_faltante", '=OR({usa_fertilizante}&""="",{usa_pesticidas}&""="",{area_finca_ha}&""="",{precio_local_por_kg}&""="",{arboles_sombra}&""="")', None, "REVISAR"),
    # --- CORREGIDO
    ("f_region_corregida", "=NOT(EXACT({region_std},{region}))", None, "CORREGIDO"),
    ("f_si_no_recodificado", '=OR(AND({usa_fertilizante}&""<>"",NOT(OR(EXACT({usa_fertilizante}&"","Sí"),EXACT({usa_fertilizante}&"","No")))),AND({usa_pesticidas}&""<>"",NOT(OR(EXACT({usa_pesticidas}&"","Sí"),EXACT({usa_pesticidas}&"","No")))))', None, "CORREGIDO"),
    ("f_coma_decimal", "=ISTEXT({area_finca_ha})", None, "CORREGIDO"),
    ("f_unidad_convertida", '={unidad_produccion}<>"kg"', None, "CORREGIDO"),
    ("f_precio_por_carga", '=AND({moneda}="COP",N({precio_local_por_kg})><umbral_precio_carga>)', None, "CORREGIDO"),
    # --- valores finales para indicadores
    ("area_cafe_valida", '=IF({f_area_cafe_mayor_finca},"",{area_cafe_ha})', "0.00", "out"),
    ("produccion_kg", '=IF(OR({f_produccion_negativa},{f_rendimiento_imposible}),"",{produccion_kg_bruta})', "#,##0.0", "out"),
    ("rendimiento_kg_ha", '=IF({f_rendimiento_imposible},"",{rendimiento_bruto})', "#,##0", "out"),
    ("edad_valida", '=IF({f_edad_imposible},"",{edad_productor})', "0", "out"),
    ("riesgo_trabajo_infantil", "=IF(OR({menores_cosecha_1}=1,{menores_no_asisten_escuela}>0),1,0)", "0", "out"),
    ("sombra_por_ha", '=IF(OR({area_cafe_valida}="",{arboles_sombra}&""=""),"",{arboles_sombra}/{area_cafe_valida})', "0.0", "out"),
    ("n_excluir", "=" + "+".join("{f_%s}" % r.codigo for r in C.REGLAS if r.nivel == "EXCLUIR"), "0", "out"),
    ("n_observaciones", "=" + "+".join("{f_%s}" % r.codigo for r in C.REGLAS if r.nivel in ("INVALIDO", "REVISAR")), "0", "out"),
    ("decision", '=IF({n_excluir}>0,"Excluida",IF({n_observaciones}>0,"Válida con observaciones","Válida"))', None, "out"),
    ("motivo", '=_xlfn.TEXTJOIN("; ",TRUE,' + ",".join(
        'IF({f_%s},"%s","")' % (r.codigo, lbl(r.codigo))
        for r in C.REGLAS if r.nivel != "CORREGIDO") + ")", None, "out"),
    ("clave_fila", '=_xlfn.TEXTJOIN("|",FALSE,A{r}:AA{r})', None, "aux"),
]
for i, (nombre, *_ ) in enumerate(CALC):
    COL[nombre] = get_column_letter(len(RAW_HDR) + i + 1)
GRUPO_FILL = {"std": HDR_STD, "EXCLUIR": HDR_EXC, "INVALIDO": HDR_INV, "REVISAR": HDR_REV,
              "CORREGIDO": HDR_COR, "out": HDR_OUT, "aux": HDR_RAW}


def expandir(plantilla: str, r: int, hoja: str = "") -> str:
    pre = f"{hoja}!" if hoja else ""
    s = re.sub(r"\{(\w+)@1\}", lambda m: f"${COL[m.group(1)]}$1", plantilla)
    s = re.sub(r"\{(\w+)@prev\}", lambda m: f"{COL[m.group(1)]}{r - 1}", s)
    s = re.sub(r"\{(\w+)\}", lambda m: f"{pre}{COL[m.group(1)]}{r}" if m.group(1) in COL else m.group(0), s)
    s = s.replace("{r}", str(r))
    s = re.sub(r"\[(\w+)\]", lambda m: f"{pre}${COL[m.group(1)]}$2:${COL[m.group(1)]}${U}", s)
    s = re.sub(r"<(\w+)>", lambda m: PREF[m.group(1)] if m.group(1) in PREF else m.group(0), s)
    return s


def rq(nombre):  # rango absoluto de una columna de qc, para otras hojas
    return f"qc!${COL[nombre]}$2:${COL[nombre]}${U}"


# ------------------------------------------------------------------ libro
wb = openpyxl.Workbook()
leeme = wb.active
leeme.title = "LEEME"

# parametros
ws = wb.create_sheet("parametros")
encabezado(ws, 1, ["parametro", "valor", "descripcion"])
for i, (k, v, d, fmt) in enumerate(PARAMS, 2):
    ws.cell(i, 1, k).font = FONT
    c = ws.cell(i, 2, v)
    c.font, c.number_format, c.fill = INPUT, fmt, PatternFill("solid", fgColor="FFFF00")
    ws.cell(i, 3, d).font = FONT
ws.cell(len(PARAMS) + 3, 1, "Celdas amarillas con texto azul = editables. Fuente: protocolo de campo del enunciado.").font = NOTA
anchos(ws, {"A": 22, "B": 14, "C": 50})

# encuestas_original (intacta)
ws = wb.create_sheet("encuestas_original")
encabezado(ws, 1, RAW_HDR, HDR_RAW)
for i, fila in enumerate(RAW, 2):
    for j, v in enumerate(fila, 1):
        ws.cell(i, j, v).font = FONT
ws.freeze_panes = "B2"

# qc
qc = wb.create_sheet("qc", 1)
encabezado(qc, 1, RAW_HDR, HDR_RAW)
for j, (nombre, _, _, grupo) in enumerate(CALC, len(RAW_HDR) + 1):
    encabezado_c = qc.cell(1, j, nombre)
    encabezado_c.font, encabezado_c.fill, encabezado_c.border = BOLD, GRUPO_FILL[grupo], LINEA
    encabezado_c.alignment = Alignment(wrap_text=True, vertical="top")
    if nombre.startswith("f_"):
        r_ = REG[nombre[2:]]
        encabezado_c.comment = Comment(f"{r_.nivel}: {r_.etiqueta}. {r_.accion}.", "QC")
for i, fila in enumerate(RAW, 2):
    for j, v in enumerate(fila, 1):
        qc.cell(i, j, v).font = FONT
    for j, (nombre, plantilla, fmt, _) in enumerate(CALC, len(RAW_HDR) + 1):
        c = qc.cell(i, j, expandir(plantilla, i))
        c.font = FONT
        if fmt:
            c.number_format = fmt
qc.freeze_panes = "B2"
qc.auto_filter.ref = f"A1:{COL['clave_fila']}{U}"
qc.row_dimensions[1].height = 45
for j in range(1, len(RAW_HDR) + len(CALC) + 1):
    qc.column_dimensions[get_column_letter(j)].width = 12
qc.column_dimensions[COL["motivo"]].width = 60
qc.column_dimensions[COL["decision"]].width = 22
qc.column_dimensions[COL["clave_fila"]].hidden = True

# formato condicional: banderas, decisión y celdas crudas con problema
rng = lambda n: f"{COL[n]}2:{COL[n]}{U}"
relleno = {"EXCLUIR": ROJO, "INVALIDO": NARANJA, "REVISAR": AMARILLO, "CORREGIDO": AZUL_CLARO}
for nombre, _, _, grupo in CALC:
    if nombre.startswith("f_"):
        qc.conditional_formatting.add(rng(nombre), FormulaRule(formula=[f"{COL[nombre]}2=TRUE"], fill=relleno[grupo]))
d = COL["decision"]
qc.conditional_formatting.add(rng("decision"), FormulaRule(formula=[f'${d}2="Excluida"'], fill=ROJO))
qc.conditional_formatting.add(rng("decision"), FormulaRule(formula=[f'${d}2="Válida con observaciones"'], fill=AMARILLO))
qc.conditional_formatting.add(rng("decision"), FormulaRule(formula=[f'${d}2="Válida"'], fill=VERDE))
CRUDAS = {  # columna cruda -> bandera que la pinta
    "region": "f_region_corregida", "area_finca_ha": "f_coma_decimal", "productor_id": "f_fuera_muestra",
    "hora_inicio": "f_duracion_corta", "hora_fin": "f_fin_antes_inicio", "fecha_encuesta": "f_fecha_fuera_ventana",
    "consentimiento": "f_sin_consentimiento", "estado_supervisor": "f_rechazada_supervisor",
    "area_cafe_ha": "f_area_cafe_mayor_finca", "produccion": "f_produccion_negativa",
    "unidad_produccion": "f_unidad_convertida", "precio_local_por_kg": "f_precio_por_carga",
    "edad_productor": "f_edad_imposible", "gps_lat": "f_gps_fuera_region", "gps_lon": "f_gps_fuera_region",
    "enumerator_id": "f_encuestador_sospechoso", "survey_id": "f_id_conflicto",
}
for cruda, flag in CRUDAS.items():
    grupo = REG[flag[2:]].nivel
    qc.conditional_formatting.add(rng(cruda), FormulaRule(formula=[f"${COL[flag]}2=TRUE"], fill=relleno[grupo]))
qc.conditional_formatting.add(f"A2:A{U}", FormulaRule(formula=[f"${COL['f_duplicado_exacto']}2=TRUE"], fill=ROJO))
for c in ("usa_fertilizante", "usa_pesticidas"):
    qc.conditional_formatting.add(rng(c), FormulaRule(formula=[f"${COL['f_si_no_recodificado']}2=TRUE"], fill=AZUL_CLARO))
qc.conditional_formatting.add(rng("duracion_min"), FormulaRule(formula=[f"${COL['duracion_min']}2<{PREF['duracion_min']}"], fill=ROJO))

# tablas de apoyo
def tabla(nombre, df, notas=None):
    w = wb.create_sheet(nombre)
    encabezado(w, 1, list(df.columns), HDR_RAW)
    for i, fila in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(fila, 1):
            w.cell(i, j, v).font = FONT
    if notas:
        w.cell(len(df) + 3, 1, notas).font = NOTA
    for j in range(1, len(df.columns) + 1):
        w.column_dimensions[get_column_letter(j)].width = 18
    return w


for hoja in ("muestra", "limites_gps", "tasas_cambio", "diccionario"):
    filas = list(wb_src[hoja].iter_rows(values_only=True))
    tabla(hoja, pd.DataFrame(filas[1:], columns=filas[0]))
tabla("mapa_regiones", pd.DataFrame(list(C.MAPA_REGIONES.items()), columns=["variante_minuscula", "region_oficial"]),
      "Variantes vistas en campo. Si aparece una nueva, la columna region_std mostrará SIN MAPEO: agrégala aquí.")
tabla("mapa_si_no", pd.DataFrame([(k, v) for k, v in C.MAPA_SI_NO.items()], columns=["respuesta_minuscula", "valor"]),
      "Las claves '1' y '0' están guardadas como texto a propósito (así llegan de campo).")

# ------------------------------------------------------------------ por_encuestador (equivale a la tabla dinámica)
pe = wb.create_sheet("por_encuestador", 2)
hdr = ["enumerator_id", "encuestas (sin copias exactas)", "duración prom. (min)", "desv. duración (min)",
       "% usa fertilizante", "desv. latitud (°)", "desv. longitud (°)", "desv. GPS (km)",
       "desv. árboles de sombra", "patrón sospechoso", "excluidas", "% excluidas"]
encabezado(pe, 1, hdr)
enums = sorted({f[RAW_HDR.index("enumerator_id")] for f in RAW})
E_, D_ = rq("enumerator_id"), rq("f_duplicado_exacto")
for i, e in enumerate(enums, 2):
    cond = f"({E_}=A{i})*({D_}=FALSE)"
    def desv(col_rng, extra=""):
        media = f"AVERAGEIFS({col_rng},{E_},A{i},{D_},FALSE{extra})"
        n = f"COUNTIFS({E_},A{i},{D_},FALSE{extra})"
        filtro = cond + (f"*({col_rng}<>\"\")" if extra else "")
        return f"=SQRT(SUMPRODUCT({filtro}*({col_rng}-{media})^2)/({n}-1))"
    vals = [
        e,
        f"=COUNTIFS({E_},A{i},{D_},FALSE)",
        f"=AVERAGEIFS({rq('duracion_min')},{E_},A{i},{D_},FALSE)",
        desv(rq("duracion_min")),
        f"=AVERAGEIFS({rq('usa_fertilizante_1')},{E_},A{i},{D_},FALSE)",
        desv(rq("gps_lat")),
        desv(rq("gps_lon")),
        f"=SQRT(F{i}^2+G{i}^2)*111",
        desv(rq("arboles_sombra"), extra=f',{rq("arboles_sombra")},"<>"'),
        f"=AND(H{i}<{PREF['sosp_gps_km']},D{i}<{PREF['sosp_dur']},I{i}<{PREF['sosp_sombra']})",
        f'=COUNTIFS({E_},A{i},{D_},FALSE,{rq("decision")},"Excluida")',
        f"=K{i}/B{i}",
    ]
    fmts = [None, "0", "0.0", "0.0", "0.0%", "0.0000", "0.0000", "#,##0.0", "0.0", None, "0", "0.0%"]
    for j, (v, fmt) in enumerate(zip(vals, fmts), 1):
        c = pe.cell(i, j, v)
        c.font = FONT
        if fmt:
            c.number_format = fmt
ult = len(enums) + 1
pe.conditional_formatting.add(f"A2:L{ult}", FormulaRule(formula=["$J2=TRUE"], fill=ROJO))
pe.conditional_formatting.add(f"L2:L{ult}", FormulaRule(formula=["AND($J2=FALSE,$L2>0.2)"], fill=AMARILLO))
notas_pe = [
    "Esta tabla reproduce con fórmulas la tabla dinámica pedida (encuestas, duración promedio, desviación y % fertilizante).",
    "Para la tabla dinámica nativa: selecciona la hoja qc > Insertar > Tabla dinámica > Filas: enumerator_id; Valores: Recuento de survey_id,",
    "Promedio y Desv. estándar de duracion_min, Promedio de usa_fertilizante_1 (formato %). Filtro: f_duplicado_exacto = FALSO.",
    "Lectura: ENU07 tiene desv. de duración ≈1 min (los demás 9-23), GPS en el mismo punto (<0,1 km) y el mismo número de árboles de sombra.",
    "Acción: excluir sus 30 encuestas hasta hacer backcheck (volver a visitar o llamar a ~10 productores al azar). ENU10 y ENU12 superan 20% excluidas: revisar sus motivos.",
]
for k, t in enumerate(notas_pe):
    pe.cell(ult + 2 + k, 1, t).font = NOTA
anchos(pe, {get_column_letter(j): 14 for j in range(1, 13)})
pe.row_dimensions[1].height = 45
pe.freeze_panes = "B2"

# ------------------------------------------------------------------ indicadores_region
ir = wb.create_sheet("indicadores_region", 3)
ir["A1"] = "Indicadores por región — solo encuestas no excluidas (Válida + Válida con observaciones)"
ir["A1"].font = TITULO
hdr = ["region", "pais", "encuestas recibidas", "encuestas válidas", "% válidas", "% usa fertilizante",
       "% usa pesticidas", "área café prom. (ha)", "rendimiento mediano (kg/ha)", "precio prom. (USD/kg)",
       "% alerta trabajo infantil", "árboles sombra/ha (mediana)"]
encabezado(ir, 3, hdr)
R_, X_ = rq("region_std"), rq("decision")
NO_EXC = f'{X_},"<>Excluida"'
def avg(col):
    return f"=AVERAGEIFS({rq(col)},{R_},A{{i}},{NO_EXC})"
def mediana(col):
    return f'=MEDIAN(IF(({R_}=A{{i}})*({X_}<>"Excluida")*ISNUMBER({rq(col)}),{rq(col)}))'
plantillas = [
    None,
    "=INDEX(limites_gps!$B$2:$B$7,MATCH(A{i},limites_gps!$A$2:$A$7,0))",
    f"=COUNTIFS({R_},A{{i}},{rq('f_duplicado_exacto')},FALSE)",
    f"=COUNTIFS({R_},A{{i}},{NO_EXC})",
    "=D{i}/C{i}",
    avg("usa_fertilizante_1"), avg("usa_pesticidas_1"), avg("area_cafe_valida"),
    ("ARR", mediana("rendimiento_kg_ha")),
    avg("precio_usd_kg"), avg("riesgo_trabajo_infantil"),
    ("ARR", mediana("sombra_por_ha")),
]
fmts = [None, None, "0", "0", "0.0%", "0.0%", "0.0%", "0.00", "#,##0", "0.00", "0.0%", "0.0"]
for i, reg in enumerate(C.ORDEN_REGIONES, 4):
    for j, (p, fmt) in enumerate(zip(plantillas, fmts), 1):
        ref = f"{get_column_letter(j)}{i}"
        if p is None:
            ir.cell(i, j, reg)
        elif isinstance(p, tuple):
            ir[ref] = ArrayFormula(ref, p[1].format(i=i))
        else:
            ir.cell(i, j, p.format(i=i))
        ir[ref].font = FONT
        if fmt:
            ir[ref].number_format = fmt
tot = len(C.ORDEN_REGIONES) + 4
ir.cell(tot, 1, "Total").font = BOLD
for j in (3, 4):
    L = get_column_letter(j)
    ir.cell(tot, j, f"=SUM({L}4:{L}{tot - 1})").font = BOLD
ir.cell(tot, 5, f"=D{tot}/C{tot}").number_format = "0.0%"

# cuadre con Python
py = pd.read_csv(PY_IND, encoding="utf-8-sig").set_index("region")
fila0 = tot + 3
ir.cell(fila0 - 1, 1, "Cuadre con Python (outputs/indicadores_por_region.csv) — diferencia Excel − Python; debe ser 0").font = BOLD
encabezado(ir, fila0, ["region", "Δ recibidas", "Δ válidas", "Δ % fertilizante (pp)", "Δ rendimiento (kg/ha)",
                       "Δ precio (USD/kg)", "Δ % trabajo infantil (pp)", "¿cuadra?"])
for k, reg in enumerate(C.ORDEN_REGIONES):
    i, fi = fila0 + 1 + k, 4 + k
    p = py.loc[reg]
    difs = [f"=C{fi}-{p.encuestas_recibidas}", f"=D{fi}-{p.encuestas_validas}",
            f"=ROUND(F{fi}*100-{p.pct_usa_fertilizante},1)", f"=ROUND(I{fi}-{p.rendimiento_mediano_kg_ha},0)",
            f"=ROUND(J{fi}-{p.precio_prom_usd_kg},2)", f"=ROUND(K{fi}*100-{p.pct_riesgo_trabajo_infantil},1)"]
    ir.cell(i, 1, reg).font = FONT
    for j, f in enumerate(difs, 2):
        ir.cell(i, j, f).font = FONT
    ir.cell(i, 8, f'=IF(AND(ABS(B{i})<1,ABS(C{i})<1,ABS(D{i})<0.1,ABS(E{i})<1,ABS(F{i})<0.01,ABS(G{i})<0.1),"Sí","NO")').font = BOLD
ir.cell(fila0 + 8, 1, "Los valores de Python están escritos en las fórmulas (redondeados a 2 decimales); vienen de correr src/run_qc.py.").font = NOTA
anchos(ir, {get_column_letter(j): 15 for j in range(1, 13)})
ir.row_dimensions[3].height = 45

# ------------------------------------------------------------------ reglas
rg = wb.create_sheet("reglas", 4)
rg["A1"] = "Tabla de reglas de calidad"
rg["A1"].font = TITULO
encabezado(rg, 3, ["regla", "nivel", "columna en qc", "filas (Excel)", "filas (Python)", "¿cuadra?",
                   "por qué importa", "qué se hizo"])
py_r = pd.read_csv(PY_REGLAS, encoding="utf-8-sig")
for k, r in enumerate(C.REGLAS):
    i = 4 + k
    col = f"f_{r.codigo}"
    vals = [r.etiqueta, r.nivel, col, f"=COUNTIF({rq(col)},TRUE)", int(py_r.loc[k, "filas"]),
            f'=IF(D{i}=E{i},"Sí","NO")', r.por_que, r.accion]
    for j, v in enumerate(vals, 1):
        rg.cell(i, j, v).font = FONT
    rg.cell(i, 2).fill = {"EXCLUIR": HDR_EXC, "INVALIDO": HDR_INV, "REVISAR": HDR_REV, "CORREGIDO": HDR_COR}[r.nivel]
i = 4 + len(C.REGLAS) + 1
rg.cell(i, 1, "Resultado").font = BOLD
for k, dec in enumerate(["Excluida", "Válida con observaciones", "Válida"]):
    rg.cell(i + 1 + k, 1, dec).font = FONT
    rg.cell(i + 1 + k, 4, f'=COUNTIF({rq("decision")},"{dec}")').font = FONT
rg.cell(i + 4, 1, "Total").font = BOLD
rg.cell(i + 4, 4, f"=SUM(D{i + 1}:D{i + 3})").font = BOLD
rg.cell(i + 6, 1, "Niveles: EXCLUIR = la encuesta no entra; INVALIDO = se anula solo ese valor; "
                  "REVISAR = se mantiene y se pide verificación; CORREGIDO = estandarización automática.").font = NOTA
rg.cell(i + 7, 1, "Una fila puede tener varias marcas, por eso la suma de 'filas' es mayor que el número de excluidas.").font = NOTA
anchos(rg, {"A": 42, "B": 12, "C": 26, "D": 12, "E": 12, "F": 10, "G": 52, "H": 44})

# ------------------------------------------------------------------ LEEME
textos = [
    ("Control de calidad — encuestas de café (práctica, datos sintéticos)", TITULO),
    ("", FONT),
    ("Hojas", BOLD),
    ("qc: copia de 'encuestas' + columnas de chequeo con fórmulas. Gris = dato crudo; azul = estandarizado; "
     "rojo = excluye; naranja = valor anulado; amarillo = revisar; verde = corrección automática.", FONT),
    ("por_encuestador: equivale a la tabla dinámica (n, duración promedio y desviación, % fertilizante) + detector de patrón sospechoso.", FONT),
    ("indicadores_region: indicadores solo con encuestas no excluidas + cuadre contra Python (debe decir 'Sí').", FONT),
    ("reglas: regla, nivel, filas afectadas (Excel vs. Python), por qué importa y qué se hizo.", FONT),
    ("parametros: umbrales del protocolo (celdas amarillas editables). mapa_regiones / mapa_si_no: tablas de estandarización.", FONT),
    ("encuestas_original: la base tal como llegó, sin tocar.", FONT),
    ("", FONT),
    ("Cómo leer una fila", BOLD),
    ("decision = Excluida si tiene alguna marca roja; Válida con observaciones si tiene naranja o amarilla; si no, Válida. "
     "motivo lista las marcas. Filtra la columna decision para revisar.", FONT),
    ("", FONT),
    ("Compatibilidad", BOLD),
    ("Funciona en Excel 2019/365 y Google Sheets (Archivo > Importar). Las medianas por región son fórmulas matriciales "
     "(MEDIAN(IF(...))); en Sheets se convierten en ARRAYFORMULA al importar.", FONT),
    ("La conversión de coma decimal no usa VALUE('1,8') porque depende del idioma de Excel; separa parte entera y decimal.", FONT),
]
for k, (t, f) in enumerate(textos, 1):
    leeme.cell(k, 1, t).font = f
leeme.column_dimensions["A"].width = 150
for k in range(1, len(textos) + 1):
    leeme.cell(k, 1).alignment = Alignment(wrap_text=True)

DESTINO.parent.mkdir(parents=True, exist_ok=True)
wb.save(DESTINO)
print("Guardado:", DESTINO, "| columnas qc:", len(RAW_HDR) + len(CALC))
