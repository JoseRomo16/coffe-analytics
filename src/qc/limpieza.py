"""Lectura y estandarización (las correcciones que no cambian la decisión)."""
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C

NUMERICAS = ["edad_productor", "area_finca_ha", "area_cafe_ha", "produccion",
             "precio_local_por_kg", "arboles_sombra", "menores_en_hogar",
             "menores_no_asisten_escuela", "gps_lat", "gps_lon"]
SI_NO = ["consentimiento", "usa_fertilizante", "usa_pesticidas", "menores_trabajan_cosecha"]


def leer_datos(carpeta: str | Path) -> dict[str, pd.DataFrame]:
    carpeta = Path(carpeta)
    leer = lambda f, **kw: pd.read_csv(carpeta / f, encoding="utf-8-sig", **kw)
    return {
        # todo como texto: así se ve exactamente lo que llegó de campo
        "encuestas": leer("base_encuestas_cafe.csv", dtype=str),
        "muestra": leer("muestra.csv"),
        "limites_gps": leer("limites_gps.csv"),
        "tasas_cambio": leer("tasas_cambio.csv"),
    }


def a_numero(s: pd.Series) -> pd.Series:
    """'1,8' -> 1.8 ; vacío -> NaN."""
    return pd.to_numeric(s.str.strip().str.replace(",", ".", regex=False), errors="coerce")


def a_binario(s: pd.Series) -> pd.Series:
    """Sí/si/SI/Yes/1 -> 1 ; No/no/0 -> 0 ; vacío -> NaN."""
    return s.str.strip().str.lower().map(C.MAPA_SI_NO).astype(float)


def estandarizar(raw: pd.DataFrame, tasas: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df.insert(0, "fila_excel", df.index + 2)  # fila 1 = encabezados

    # región
    df["region_original"] = df["region"]
    df["region"] = df["region"].str.strip().str.lower().map(C.MAPA_REGIONES)
    df["f_region_corregida"] = df["region"] != df["region_original"]

    # Sí/No -> 1/0 (se marca solo en las dos preguntas de prácticas agrícolas)
    no_estandar = lambda c: raw[c].notna() & ~raw[c].isin(["Sí", "No"])
    df["f_si_no_recodificado"] = no_estandar("usa_fertilizante") | no_estandar("usa_pesticidas")
    for c in SI_NO:
        df[c] = a_binario(raw[c])

    # números con coma decimal
    df["f_coma_decimal"] = raw["area_finca_ha"].str.contains(",", na=False)
    for c in NUMERICAS:
        df[c] = a_numero(raw[c])

    # producción a kg
    df["f_unidad_convertida"] = df["unidad_produccion"] != "kg"
    df["produccion_kg"] = df["produccion"] * df["unidad_produccion"].map(C.KG_POR_UNIDAD)

    # precio registrado por carga (solo COP)
    por_carga = (df["moneda"] == "COP") & (df["precio_local_por_kg"] > C.UMBRAL_PRECIO_POR_CARGA_COP)
    df["f_precio_por_carga"] = por_carga
    df.loc[por_carga, "precio_local_por_kg"] /= C.KG_POR_UNIDAD["carga"]
    tasa = df["moneda"].map(tasas.set_index("moneda")["unidades_por_usd"])
    df["precio_usd_kg"] = df["precio_local_por_kg"] / tasa

    # fechas y duración
    df["fecha"] = pd.to_datetime(df["fecha_encuesta"], errors="coerce")
    ini = pd.to_datetime(df["fecha_encuesta"] + " " + df["hora_inicio"], errors="coerce")
    fin = pd.to_datetime(df["fecha_encuesta"] + " " + df["hora_fin"], errors="coerce")
    df["duracion_min"] = (fin - ini).dt.total_seconds() / 60
    return df
