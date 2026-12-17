"""Parámetros del protocolo de campo y catálogo de reglas de calidad.

Todo umbral vive aquí (y en la hoja `parametros` del Excel) para que Python y
Excel apliquen exactamente las mismas reglas.
"""
from dataclasses import dataclass

# ---------------------------------------------------------------- parámetros
FECHA_INICIO = "2026-10-01"
FECHA_FIN = "2026-11-30"
DURACION_MIN_CONFIABLE = 30        # minutos; menos que esto se excluye
RENDIMIENTO_MAX_KG_HA = 4000       # kg de pergamino seco por ha
KG_POR_UNIDAD = {"kg": 1.0, "carga": 125.0, "arroba": 12.5}
UMBRAL_PRECIO_POR_CARGA_COP = 200_000   # un precio por kg en COP mayor a esto es precio por carga
EDAD_MIN, EDAD_MAX = 15, 100

# Encuestador sospechoso: casi sin variación en GPS, duración y árboles de sombra.
SOSP_DESV_GPS_KM = 1.0
SOSP_DESV_DURACION_MIN = 3.0
SOSP_DESV_SOMBRA = 5.0

# Variantes de región vistas en campo -> nombre oficial (clave en minúscula y sin espacios extremos)
MAPA_REGIONES = {
    "nariño": "Nariño", "narino": "Nariño",
    "huila": "Huila",
    "cauca": "Cauca", "cuaca": "Cauca",
    "copán": "Copán", "copan": "Copán",
    "huehuetenango": "Huehuetenango",
    "cajamarca": "Cajamarca", "cajamarka": "Cajamarca",
}
MAPA_SI_NO = {"sí": 1, "si": 1, "yes": 1, "1": 1, "no": 0, "0": 0}

ORDEN_REGIONES = ["Nariño", "Huila", "Cauca", "Copán", "Huehuetenango", "Cajamarca"]


# ---------------------------------------------------------------- reglas
@dataclass(frozen=True)
class Regla:
    codigo: str     # nombre de la columna de marca: f_<codigo>
    nivel: str      # EXCLUIR | INVALIDO | REVISAR | CORREGIDO
    etiqueta: str   # texto corto para la columna `motivo`
    por_que: str
    accion: str


REGLAS = [
    # --- excluyen la encuesta completa EXCLUIR
    Regla("duplicado_exacto", "EXCLUIR", "duplicado exacto",
          "Contaría dos veces el mismo hogar", "Excluir la copia y conservar la primera"),
    Regla("id_conflicto", "EXCLUIR", "survey_id repetido con respuestas distintas",
          "No se sabe cuál versión es la correcta", "Excluir ambas y pedir aclaración a campo"),
    Regla("sin_consentimiento", "EXCLUIR", "sin consentimiento",
          "Requisito ético y legal", "Excluir"),
    Regla("rechazada_supervisor", "EXCLUIR", "rechazada por supervisor",
          "Ya fue revisada y no pasó", "Excluir"),
    Regla("fuera_muestra", "EXCLUIR", "productor fuera de la muestra de su región",
          "Error de aleatorización: rompe la representatividad", "Excluir"),
    Regla("fecha_fuera_ventana", "EXCLUIR", "fecha fuera del operativo",
          "Fecha mal digitada o encuesta de otro operativo", "Excluir"),
    Regla("fin_antes_inicio", "EXCLUIR", "hora de fin antes del inicio",
          "Tiempos no confiables", "Excluir"),
    Regla("duracion_corta", "EXCLUIR", "duración < 30 min",
          "Una entrevista de ~1 hora no se completa bien en ese tiempo", "Excluir"),
    Regla("encuestador_sospechoso", "EXCLUIR", "encuestador con patrón sospechoso (backcheck)",
          "Posible encuesta inventada o hecha sin visitar la finca",
          "Excluir hasta hacer backcheck"),
    # --- el valor se anula, la encuesta sigue INVALIDO
    Regla("area_cafe_mayor_finca", "INVALIDO", "área de café > área de finca",
          "Valor imposible", "Anular área de café y rendimiento"),
    Regla("produccion_negativa", "INVALIDO", "producción negativa",
          "Valor imposible", "Anular producción y rendimiento"),
    Regla("rendimiento_imposible", "INVALIDO", "rendimiento > 4.000 kg/ha",
          "No es creíble para un pequeño productor (probable cero de más)",
          "Anular producción y rendimiento"),
    Regla("edad_imposible", "INVALIDO", "edad fuera de 15-100",
          "Error de digitación", "Anular la edad"),
    # --- se conserva y se marca para revisión REVISAR
    Regla("gps_fuera_region", "REVISAR", "GPS fuera de la caja de la región",
          "Puede ser error del aparato o de digitación", "Mantener y pedir verificación"),
    Regla("menores_inconsistente", "REVISAR", "menores en cosecha pero 0 menores en hogar",
          "Inconsistencia interna", "Mantener y revisar con el encuestador"),
    Regla("valor_faltante", "REVISAR", "valor faltante en variable clave",
          "Reduce el denominador del indicador", "Mantener; el indicador usa los datos disponibles"),
    # --- correcciones automáticas (no afectan la decisión) CORREGIDO
    Regla("region_corregida", "CORREGIDO", "región estandarizada",
          "Si no, la región se parte en varias", "Corregir"),
    Regla("si_no_recodificado", "CORREGIDO", "Sí/No recodificado",
          "Para poder promediar como 1/0", "Corregir a 1/   0"),
    Regla("coma_decimal", "CORREGIDO", "coma decimal convertida",
          "El número estaba guardado como texto", "Convertir a número"),
    Regla("unidad_convertida", "CORREGIDO", "producción convertida a kg",
          "Cargas y arrobas no son comparables con kg", "Multiplicar por 125 o 12,5"),
    Regla("precio_por_carga", "CORREGIDO", "precio por carga pasado a kg",
          "Precio en COP > 200.000 por kg es precio de una carga", "Dividir por 125"),
]
