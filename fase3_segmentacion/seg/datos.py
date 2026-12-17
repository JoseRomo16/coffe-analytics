"""Lectura del mart `v_mart_pais_features` desde DuckDB (local) o BigQuery."""
from pathlib import Path

import pandas as pd

VISTA = "v_mart_pais_features"


def leer_mart_duckdb(ruta: Path) -> pd.DataFrame:
    import duckdb
    con = duckdb.connect(str(ruta), read_only=True)
    try:
        return con.execute(f"SELECT * FROM {VISTA}").df()
    finally:
        con.close()


def leer_mart_bigquery(proyecto: str, dataset: str = "cafe_global", cliente=None) -> pd.DataFrame:
    from google.cloud import bigquery
    cliente = cliente or bigquery.Client(project=proyecto)
    return cliente.query(f"SELECT * FROM `{proyecto}.{dataset}.{VISTA}`").to_dataframe()
