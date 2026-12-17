"""Reglas de calidad: cada regla crea una columna booleana f_<codigo>."""
import numpy as np
import pandas as pd

from . import config as C


def calidad_por_encuestador(df: pd.DataFrame) -> pd.DataFrame:
    """Resumen por encuestador (equivale a la tabla dinámica de Excel).

    Se calcula sobre las filas que no son copia exacta, para no contar dos veces.
    """
    base = df[~df["f_duplicado_exacto"]]
    g = base.groupby("enumerator_id")
    enc = pd.DataFrame({
        "encuestas": g.size(),
        "duracion_prom_min": g["duracion_min"].mean(),
        "duracion_desv_min": g["duracion_min"].std(),
        "pct_usa_fertilizante": g["usa_fertilizante"].mean() * 100,
        "desv_gps_km": np.sqrt(g["gps_lat"].std() ** 2 + g["gps_lon"].std() ** 2) * 111,
        "desv_arboles_sombra": g["arboles_sombra"].std(),
    })
    enc["sospechoso"] = ((enc["desv_gps_km"] < C.SOSP_DESV_GPS_KM)
                         & (enc["duracion_desv_min"] < C.SOSP_DESV_DURACION_MIN)
                         & (enc["desv_arboles_sombra"] < C.SOSP_DESV_SOMBRA))
    return enc


def aplicar_reglas(df: pd.DataFrame, raw: pd.DataFrame, muestra: pd.DataFrame,
                   limites: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.copy()

    # ---------------- EXCLUIR
    df["f_duplicado_exacto"] = raw.duplicated(keep="first")
    sin_copias = df[~df["f_duplicado_exacto"]]
    ids_repetidos = sin_copias["survey_id"][sin_copias["survey_id"].duplicated(keep=False)]
    df["f_id_conflicto"] = ~df["f_duplicado_exacto"] & df["survey_id"].isin(ids_repetidos)
    df["f_sin_consentimiento"] = df["consentimiento"] != 1
    df["f_rechazada_supervisor"] = df["estado_supervisor"].str.strip().str.lower() == "rechazada"
    pares_muestra = set(zip(muestra["productor_id"], muestra["region"]))
    df["f_fuera_muestra"] = [(p, r) not in pares_muestra for p, r in zip(df["productor_id"], df["region"])]
    df["f_fecha_fuera_ventana"] = ~df["fecha"].between(C.FECHA_INICIO, C.FECHA_FIN)
    df["f_fin_antes_inicio"] = df["duracion_min"] < 0
    df["f_duracion_corta"] = (df["duracion_min"] >= 0) & (df["duracion_min"] < C.DURACION_MIN_CONFIABLE)

    enc = calidad_por_encuestador(df)
    df["f_encuestador_sospechoso"] = df["enumerator_id"].isin(enc.index[enc["sospechoso"]])

    # ---------------- INVALIDO (se anula el valor, la encuesta sigue)
    df["f_area_cafe_mayor_finca"] = df["area_cafe_ha"] > df["area_finca_ha"]
    df.loc[df["f_area_cafe_mayor_finca"], "area_cafe_ha"] = np.nan

    df["f_produccion_negativa"] = df["produccion_kg"] < 0
    df.loc[df["f_produccion_negativa"], "produccion_kg"] = np.nan

    df["rendimiento_kg_ha"] = df["produccion_kg"] / df["area_cafe_ha"]
    df["f_rendimiento_imposible"] = df["rendimiento_kg_ha"] > C.RENDIMIENTO_MAX_KG_HA
    df.loc[df["f_rendimiento_imposible"], ["produccion_kg", "rendimiento_kg_ha"]] = np.nan

    df["f_edad_imposible"] = df["edad_productor"].notna() & ~df["edad_productor"].between(C.EDAD_MIN, C.EDAD_MAX)
    df.loc[df["f_edad_imposible"], "edad_productor"] = np.nan

    # ---------------- REVISAR
    caja = limites.set_index("region").reindex(df["region"]).set_index(df.index)
    dentro = (df["gps_lat"].between(caja["lat_min"], caja["lat_max"])
              & df["gps_lon"].between(caja["lon_min"], caja["lon_max"]))
    df["f_gps_fuera_region"] = ~dentro
    df["f_menores_inconsistente"] = (df["menores_trabajan_cosecha"] == 1) & (df["menores_en_hogar"] == 0)
    claves = ["usa_fertilizante", "usa_pesticidas", "area_finca_ha", "precio_local_por_kg", "arboles_sombra"]
    df["f_valor_faltante"] = raw[claves].isna().any(axis=1)

    # ---------------- variables derivadas
    df["riesgo_trabajo_infantil"] = ((df["menores_trabajan_cosecha"] == 1)
                                     | (df["menores_no_asisten_escuela"] > 0)).astype(int)
    df["sombra_por_ha"] = df["arboles_sombra"] / df["area_cafe_ha"]

    # ---------------- decisión y motivo
    def cols(nivel):
        return [f"f_{r.codigo}" for r in C.REGLAS if r.nivel == nivel]

    excluir = df[cols("EXCLUIR")].any(axis=1)
    observar = df[cols("INVALIDO") + cols("REVISAR")].any(axis=1)
    df["decision"] = np.select([excluir, observar], ["Excluida", "Válida con observaciones"], "Válida")
    etiquetas = {f"f_{r.codigo}": r.etiqueta for r in C.REGLAS if r.nivel != "CORREGIDO"}
    df["motivo"] = df[list(etiquetas)].apply(
        lambda fila: "; ".join(etiquetas[c] for c, v in fila.items() if v), axis=1)

    enc["pct_excluidas"] = (df[~df["f_duplicado_exacto"]]
                            .assign(x=lambda d: d["decision"] == "Excluida")
                            .groupby("enumerator_id")["x"].mean() * 100)
    return df, enc
