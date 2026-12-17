"""Transform: tablas ordenadas (tidy), unidades homogéneas (toneladas) y reporte de calidad."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .fuentes import ATRIBUTOS_PSD, FUENTES, PAISES_CONTEXTO, PAISES_FOCO, USDA_A_ISO3

T_POR_MIL_BOLSAS_60KG = 60.0   # 1.000 bolsas × 60 kg = 60.000 kg = 60 t


# ------------------------------------------------------------------ FAOSTAT vía OWID
def leer_owid(ruta: Path, nombre_valor: str) -> pd.DataFrame:
    """Formato OWID 'full': Entity, Code, Year, <una columna con el indicador>."""
    df = pd.read_csv(ruta)
    base = ["Entity", "Code", "Year"]
    faltan = [c for c in base if c not in df.columns]
    if faltan:
        raise ValueError(f"{ruta.name}: faltan columnas {faltan}. Columnas: {list(df.columns)}")
    valor = [c for c in df.columns if c not in base and not c.lower().startswith("annotation")]
    if len(valor) != 1:
        raise ValueError(f"{ruta.name}: se esperaba 1 columna de valor y hay {valor}")
    return df.rename(columns={"Entity": "pais", "Code": "iso3", "Year": "anio", valor[0]: nombre_valor})[
        ["pais", "iso3", "anio", nombre_valor]]


def transformar_fao(carpeta: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    prod = leer_owid(carpeta / FUENTES["owid_produccion"]["archivo"], "produccion_t")
    rend = leer_owid(carpeta / FUENTES["owid_rendimiento"]["archivo"], "rendimiento_t_ha")
    df = prod.merge(rend, on=["pais", "iso3", "anio"], how="left")

    mundo = df[df["iso3"] == "OWID_WRL"][["anio", "produccion_t"]].rename(columns={"produccion_t": "produccion_mundial_t"})
    # países = código ISO de 3 letras; se descartan agregados regionales de OWID/FAO (sin código u OWID_*)
    paises = df[df["iso3"].notna() & ~df["iso3"].astype(str).str.startswith("OWID_")].copy()
    paises["area_cosechada_ha"] = paises["produccion_t"] / paises["rendimiento_t_ha"].replace(0, np.nan)
    paises = paises.merge(mundo, on="anio", how="left")
    paises["participacion_mundial"] = paises["produccion_t"] / paises["produccion_mundial_t"]
    paises["fuente"] = "FAOSTAT vía Our World in Data"
    return paises.sort_values(["iso3", "anio"]).reset_index(drop=True), mundo


# ------------------------------------------------------------------ USDA PSD
def _col(df: pd.DataFrame, *candidatas: str) -> str:
    norm = {c.lower().replace(" ", "_"): c for c in df.columns}
    for c in candidatas:
        if c in norm:
            return norm[c]
    raise ValueError(f"No encuentro ninguna de {candidatas} en {list(df.columns)}")


def leer_psd(ruta_zip: Path) -> pd.DataFrame:
    with zipfile.ZipFile(ruta_zip) as z:
        nombre = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        df = pd.read_csv(io.BytesIO(z.read(nombre)))
    c = {
        "pais": _col(df, "country_name", "country"),
        "anio_mercado": _col(df, "market_year"),
        "atributo": _col(df, "attribute_description", "attribute"),
        "unidad": _col(df, "unit_description", "unit"),
        "valor": _col(df, "value"),
    }
    return df[list(c.values())].set_axis(list(c), axis=1)


def transformar_usda(carpeta: Path, nombres_iso3: dict[str, str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    psd = leer_psd(carpeta / FUENTES["usda_psd_cafe"]["archivo"])
    psd["atributo"] = psd["atributo"].str.strip()
    psd = psd[psd["atributo"].isin(ATRIBUTOS_PSD)].copy()
    en_bolsas = psd["unidad"].str.contains("1000 60 KG BAGS", case=False, na=False)
    psd["valor_t"] = np.where(en_bolsas, psd["valor"] * T_POR_MIL_BOLSAS_60KG, np.nan)
    psd["iso3"] = psd["pais"].map(lambda p: USDA_A_ISO3.get(p, nombres_iso3.get(p)))
    psd["fuente"] = "USDA FAS PSD"

    ancho = (psd.pivot_table(index=["iso3", "pais", "anio_mercado"], columns="atributo",
                             values="valor_t", aggfunc="first")   # PSD trae 1 fila por país-año-atributo
             .rename(columns=ATRIBUTOS_PSD).reset_index())
    ancho.columns.name = None
    # todas las columnas existen aunque un atributo no venga en el archivo (las vistas SQL las usan)
    ancho = ancho.reindex(columns=["iso3", "pais", "anio_mercado", *ATRIBUTOS_PSD.values()])
    ancho = ancho.dropna(subset=["iso3"])
    return psd.reset_index(drop=True), ancho


# ------------------------------------------------------------------ dimensiones y calidad
def dim_pais(fao: pd.DataFrame) -> pd.DataFrame:
    d = fao[["iso3", "pais"]].drop_duplicates("iso3").copy()
    d["pais_es"] = d["iso3"].map(PAISES_FOCO)
    d["grupo"] = np.select([d["iso3"].isin(PAISES_FOCO), d["iso3"].isin(PAISES_CONTEXTO)],
                           ["foco (práctica)", "gran productor"], "resto")
    return d.sort_values("iso3").reset_index(drop=True)


def reporte_calidad(fao: pd.DataFrame, usda_largo: pd.DataFrame) -> pd.DataFrame:
    """Las mismas ideas de la Parte A, aplicadas a datos oficiales."""
    chk = []
    def add(tabla, regla, n, detalle=""):
        chk.append({"tabla": tabla, "regla": regla, "filas": int(n), "detalle": detalle})

    add("fao", "llave (iso3, anio) duplicada", fao.duplicated(["iso3", "anio"]).sum())
    add("fao", "producción negativa", (fao["produccion_t"] < 0).sum())
    add("fao", "producción sin rendimiento (no se puede calcular área)", fao["rendimiento_t_ha"].isna().sum())
    alto = fao[fao["rendimiento_t_ha"] > 4]
    add("fao", "rendimiento > 4 t/ha de café verde (revisar)", len(alto),
        ", ".join(sorted(set(alto["iso3"])))[:200])
    suma = fao.groupby("anio")["produccion_t"].sum() / fao.groupby("anio")["produccion_mundial_t"].first()
    fuera = suma[(suma < 0.97) | (suma > 1.03)]
    add("fao", "suma de países difiere del total mundial en más de 3 %", len(fuera),
        ", ".join(map(str, fuera.index[:10])))
    sin_iso = usda_largo[usda_largo["iso3"].isna()]["pais"].unique()
    add("usda", "país USDA sin código ISO3 (no se cruza con FAO)", len(sin_iso), ", ".join(sorted(sin_iso))[:300])
    add("usda", "unidad distinta de 1000 bolsas de 60 kg (valor_t vacío)", usda_largo["valor_t"].isna().sum())
    add("usda", "valor negativo", (usda_largo["valor"] < 0).sum())
    return pd.DataFrame(chk)


def transformar(carpeta_raw: Path, carpeta_out: Path) -> dict[str, pd.DataFrame]:
    fao, mundo = transformar_fao(carpeta_raw)
    nombres = dict(zip(fao["pais"], fao["iso3"]))
    usda_largo, usda_ancho = transformar_usda(carpeta_raw, nombres)
    tablas = {
        "dim_pais": dim_pais(fao),
        "fao_produccion_pais_anio": fao,
        "fao_produccion_mundial": mundo,
        "usda_psd_cafe_largo": usda_largo,
        "usda_psd_cafe_pais_anio": usda_ancho,
        "reporte_calidad": reporte_calidad(fao, usda_largo),
    }
    carpeta_out.mkdir(parents=True, exist_ok=True)
    for nombre, t in tablas.items():
        t.to_csv(carpeta_out / f"{nombre}.csv", index=False, encoding="utf-8")
    return tablas
