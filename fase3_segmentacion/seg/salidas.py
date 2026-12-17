"""Tablas finales de la segmentación y su carga a DuckDB / BigQuery."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from . import config as C

SQL_VISTAS = Path(__file__).resolve().parents[1] / "sql" / "vistas.sql"


def nombrar(perfil: pd.DataFrame) -> dict[int, str]:
    """Nombres a partir del perfil (medianas en unidades originales), con reglas explícitas y no a ojo.

    Orientado al consumo interno: exporta menos de la mitad de lo que produce. El resto se ordena por producción
    mediana: el de mayor escala, el de menor escala y, si hay más de dos, los intermedios.
    """
    nombres = {}
    exportadores = perfil[perfil["proporcion_exportada"] >= 0.5].sort_values("produccion_media_5a_t", ascending=False)
    for c in perfil.index[perfil["proporcion_exportada"] < 0.5]:
        nombres[int(c)] = "Orientados al consumo interno"
    n = len(exportadores)
    for pos, c in enumerate(exportadores.index):
        if n == 1:
            nombres[int(c)] = "Exportadores"
        elif pos == 0:
            nombres[int(c)] = "Exportadores de mayor escala"
        elif pos == n - 1:
            nombres[int(c)] = "Exportadores de menor escala"
        else:
            nombres[int(c)] = f"Exportadores de escala intermedia ({pos})"
    return nombres


def proyeccion_pca(z: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    pca = PCA(n_components=2, random_state=C.SEMILLA)
    xy = pca.fit_transform(z)
    return pd.DataFrame(xy, index=z.index, columns=["pc1", "pc2"]), pca.explained_variance_ratio_


def tabla_paises(mart, prep, ajuste, est, ward, nombres, pca_xy, k) -> pd.DataFrame:
    seg = prep["segmentables"].set_index("iso3")
    base = mart.set_index("iso3")[["pais", "grupo"]]
    t = base.join(pd.DataFrame({
        "segmentado": True,
        "cluster": ajuste["etiquetas"],
        "distancia_centroide": ajuste["distancia_centroide"],
        "silueta_pais": ajuste["silueta_pais"],
        "estabilidad_pais": est["por_pais"],
        "cluster_ward": ward["etiquetas_ward"],
    }, index=seg.index).join(pca_xy), how="left")
    t["cluster_nombre"] = t["cluster"].map(nombres)
    t["segmentado"] = t["segmentado"].fillna(False).astype(bool)
    exc = prep["excluidos"].set_index("iso3")["motivo_exclusion"]
    t["motivo_exclusion"] = exc.reindex(t.index).fillna("")
    t["cluster"] = t["cluster"].astype("Int64")
    t["cluster_ward"] = t["cluster_ward"].astype("Int64")
    t["k"] = k
    t["umbral_produccion_t"] = C.UMBRAL_PRODUCCION_T
    return t.reset_index()[["iso3", "pais", "grupo", "segmentado", "cluster", "cluster_nombre", "distancia_centroide",
                            "silueta_pais", "estabilidad_pais", "cluster_ward", "pc1", "pc2", "motivo_exclusion",
                            "k", "umbral_produccion_t"]]


def tabla_perfil(perfil: pd.DataFrame, nombres: dict[int, str]) -> pd.DataFrame:
    p = perfil.copy()
    p.insert(0, "cluster_nombre", [nombres[int(c)] for c in p.index])
    return p.reset_index()


# --------------------------------------------------------------------- carga
def _sentencias_vistas(prefijo: str) -> list[str]:
    texto = SQL_VISTAS.read_text(encoding="utf-8").replace("{ds}", prefijo)
    limpio = "\n".join(linea for linea in texto.splitlines() if not linea.strip().startswith("--"))
    return [s.strip() for s in limpio.split(";") if s.strip()]


def cargar_duckdb(tablas: dict[str, pd.DataFrame], ruta: Path) -> None:
    import duckdb
    con = duckdb.connect(str(ruta))
    try:
        for nombre, df in tablas.items():
            con.register("tmp_df", df)
            con.execute(f"CREATE OR REPLACE TABLE {nombre} AS SELECT * FROM tmp_df")
            con.unregister("tmp_df")
        for s in _sentencias_vistas(""):
            con.execute(s)
    finally:
        con.close()


def cargar_bigquery(tablas: dict[str, pd.DataFrame], proyecto: str, dataset: str, cliente=None) -> None:
    from google.cloud import bigquery
    cliente = cliente or bigquery.Client(project=proyecto)
    cfg = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE", autodetect=True)
    for nombre, df in tablas.items():
        cliente.load_table_from_dataframe(df, f"{proyecto}.{dataset}.{nombre}", job_config=cfg).result()
    for s in _sentencias_vistas(f"`{proyecto}.{dataset}`."):
        cliente.query(s).result()
