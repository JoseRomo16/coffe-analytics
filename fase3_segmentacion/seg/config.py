"""Parámetros de la segmentación. Un solo lugar para las decisiones de diseño."""

UMBRAL_PRODUCCION_T = 10_000   # producción media 5 años mínima (t de café verde); por debajo los cocientes son inestables
MIN_ANIOS_FAO = 3              # años con producción FAO dentro de la ventana de 5
PAISES_FOCO = ("COL", "HND", "GTM", "PER")

# variable -> transformación antes de escalar
VARIABLES = {
    "produccion_media_5a_t": "log10",
    "rendimiento_medio_5a_t_ha": "log10",
    "crecimiento_anual_compuesto_10a": "ninguna",
    "coef_variacion_produccion_10a": "ninguna",
    "proporcion_exportada": "recorte_0_1",   # >1 ocurre por reexportaciones o desfase de año
    "proporcion_arabica": "ninguna",
    "consumo_interno_sobre_produccion": "log1p",
}
# Fuera a propósito: area (r = 0,81 con producción), participación mundial (es producción otra vez), existencias (ruido)

# --- elección de k y validación
K_RANGO = range(2, 7)
MIN_TAMANO_CLUSTER = 3         # un cluster de 1-2 países no es un segmento
TOLERANCIA_SILUETA = 0.01      # k con silueta a menos de esto del mejor se desempatan por Davies-Bouldin
SEMILLA = 42
N_INIT = 50
N_REMUESTREOS = 200
FRACCION_REMUESTREO = 0.8
