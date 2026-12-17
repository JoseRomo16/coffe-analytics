"""Indicadores por región (solo encuestas no excluidas) y tabla de reglas."""
import pandas as pd

from . import config as C


def indicadores_por_region(df: pd.DataFrame, limites: pd.DataFrame) -> pd.DataFrame:
    recibidas = df[~df["f_duplicado_exacto"]]          # una copia exacta no es una encuesta recibida
    usables = df[df["decision"] != "Excluida"]
    g = usables.groupby("region")
    ind = pd.DataFrame({
        "pais": limites.set_index("region")["pais"],
        "encuestas_recibidas": recibidas.groupby("region").size(),
        "encuestas_validas": g.size(),
        "pct_usa_fertilizante": g["usa_fertilizante"].mean() * 100,
        "pct_usa_pesticidas": g["usa_pesticidas"].mean() * 100,
        "area_cafe_prom_ha": g["area_cafe_ha"].mean(),
        "rendimiento_mediano_kg_ha": g["rendimiento_kg_ha"].median(),
        "precio_prom_usd_kg": g["precio_usd_kg"].mean(),
        "pct_riesgo_trabajo_infantil": g["riesgo_trabajo_infantil"].mean() * 100,
        "arboles_sombra_por_ha_mediana": g["sombra_por_ha"].median(),
    }).reindex(C.ORDEN_REGIONES)
    ind.insert(3, "pct_validas", ind["encuestas_validas"] / ind["encuestas_recibidas"] * 100)
    ind.index.name = "region"
    return ind


def tabla_reglas(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([{
        "regla": r.etiqueta, "nivel": r.nivel, "filas": int(df[f"f_{r.codigo}"].sum()),
        "por_que_importa": r.por_que, "que_se_hizo": r.accion,
    } for r in C.REGLAS])
