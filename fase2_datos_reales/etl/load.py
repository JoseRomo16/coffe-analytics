"""Load: sube las tablas procesadas a la base de datos y crea las vistas para Looker Studio.

Destinos:
  duckdb    archivo local (por defecto). Sirve para desarrollar y probar sin nube.
  bigquery  recomendado para Looker Studio (conector nativo, sandbox gratis sin tarjeta).
  postgres  cualquier Postgres accesible por Looker (p. ej. Supabase); URL en DATABASE_URL.
"""
from pathlib import Path

import pandas as pd

SQL_VISTAS = Path(__file__).resolve().parents[1] / "sql" / "vistas.sql"


def _sentencias_vistas(prefijo: str) -> list[str]:
    texto = SQL_VISTAS.read_text(encoding="utf-8").replace("{ds}", prefijo)
    sin_comentarios = "\n".join(linea for linea in texto.splitlines() if not linea.strip().startswith("--"))
    return [s.strip() for s in sin_comentarios.split(";") if s.strip()]


def cargar_duckdb(tablas: dict[str, pd.DataFrame], ruta: Path, esquema: str | None = None, vistas: bool = True) -> None:
    import duckdb
    con = duckdb.connect(str(ruta))
    pref = f"{esquema}." if esquema else ""
    if esquema:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
    for nombre, df in tablas.items():
        con.register("tmp_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {pref}{nombre} AS SELECT * FROM tmp_df")
        con.unregister("tmp_df")
    if vistas:
        for s in _sentencias_vistas(pref):
            con.execute(s)
    con.close()


def cargar_bigquery(tablas: dict[str, pd.DataFrame], proyecto: str, dataset: str, ubicacion: str = "US",
                    vistas: bool = True, cliente=None) -> None:
    from google.cloud import bigquery
    cliente = cliente or bigquery.Client(project=proyecto)
    ds = bigquery.Dataset(f"{proyecto}.{dataset}")
    ds.location = ubicacion
    cliente.create_dataset(ds, exists_ok=True)
    cfg = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE", autodetect=True)
    for nombre, df in tablas.items():
        cliente.load_table_from_dataframe(df, f"{proyecto}.{dataset}.{nombre}", job_config=cfg).result()
        print(f"  BigQuery: {dataset}.{nombre} ({len(df):,} filas)")
    if vistas:
        for s in _sentencias_vistas(f"`{proyecto}.{dataset}`."):
            cliente.query(s).result()


def cargar_postgres(tablas: dict[str, pd.DataFrame], url: str, esquema: str = "cafe", vistas: bool = True) -> None:
    from sqlalchemy import create_engine, text
    motor = create_engine(url)
    with motor.begin() as con:
        con.execute(text(f"CREATE SCHEMA IF NOT EXISTS {esquema}"))
        for s in _sentencias_vistas(f"{esquema}.") if vistas else []:   # borra vistas viejas antes de reemplazar tablas
            nombre_vista = s.split("VIEW", 1)[1].split("AS", 1)[0].strip()
            con.execute(text(f"DROP VIEW IF EXISTS {nombre_vista} CASCADE"))
    for nombre, df in tablas.items():
        df.to_sql(nombre, motor, schema=esquema, if_exists="replace", index=False)
    if vistas:
        with motor.begin() as con:
            for s in _sentencias_vistas(f"{esquema}."):
                con.execute(text(s))
