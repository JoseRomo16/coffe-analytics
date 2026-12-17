"""Fase 3: segmentación de países productores con K-means sobre v_mart_pais_features.

Ejemplos (desde fase3_segmentacion/):
    python run_segmentacion.py                                              # lee ../fase2_datos_reales/cafe.duckdb
    python run_segmentacion.py --origen bigquery --proyecto <ID>
    python run_segmentacion.py --destino duckdb bigquery --proyecto <ID>   # además carga las tablas de resultados
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from seg import config as C  # noqa: E402
from seg import datos, graficos, modelo, preparacion, salidas  # noqa: E402


def ejecutar(mart: pd.DataFrame, k: int | None = None, remuestreos: int = C.N_REMUESTREOS) -> dict:
    prep = preparacion.preparar(mart)
    z = prep["z"]
    evaluacion = modelo.evaluar_k(z)
    k = k or modelo.elegir_k(evaluacion)
    ajuste = modelo.ajustar(z, k)
    est = modelo.estabilidad(z, ajuste["etiquetas"], k, n=remuestreos)
    ward = modelo.contraste_ward(z, ajuste["etiquetas"], k)
    perf = modelo.perfil(prep["segmentables"], ajuste["etiquetas"])
    nombres = salidas.nombrar(perf)
    xy, varianza = salidas.proyeccion_pca(z)
    tabla = salidas.tabla_paises(mart, prep, ajuste, est, ward, nombres, xy, k)
    sens = modelo.sensibilidad(mart, ajuste["etiquetas"], k)
    centros = ajuste["centros_z"].set_index(perf.index)
    resumen = {
        "k": k, "n_segmentados": int(len(z)), "n_excluidos": int(len(prep["excluidos"])),
        "silueta": float(evaluacion.set_index("k").loc[k, "silueta"]),
        "estabilidad_ari_medio": est["ari_medio"], "estabilidad_ari_p10": est["ari_p10"],
        "ari_kmeans_vs_ward": ward["ari_kmeans_vs_ward"],
        "sensibilidad_umbral": sens.round(3).to_dict("records"),
        "n_exportada_recortada": prep["n_recortados_exportada"],
        "varianza_pca": [float(v) for v in varianza],
    }
    return {"prep": prep, "evaluacion": evaluacion, "ajuste": ajuste, "est": est, "ward": ward, "perfil": perf,
            "nombres": nombres, "tabla": tabla, "sensibilidad": sens, "centros_z": centros, "resumen": resumen,
            "varianza": varianza}


def guardar(r: dict, salida: Path) -> dict[str, pd.DataFrame]:
    salida.mkdir(parents=True, exist_ok=True)
    kw = dict(index=False, encoding="utf-8-sig")
    tablas = {
        "segmentacion_paises": r["tabla"],
        "segmentacion_perfil": salidas.tabla_perfil(r["perfil"], r["nombres"]),
        "segmentacion_evaluacion_k": r["evaluacion"].assign(elegido=lambda d: d["k"] == r["resumen"]["k"]),
    }
    for nombre, t in tablas.items():
        t.round(4).to_csv(salida / f"{nombre}.csv", **kw)
    (salida / "resumen.json").write_text(json.dumps(r["resumen"], indent=2, ensure_ascii=False), encoding="utf-8")
    g = salida / "graficos"
    graficos.mapa_clusters(r["tabla"], r["varianza"], g / "g1_mapa_clusters.png")
    graficos.perfil_clusters(r["perfil"], r["centros_z"], r["nombres"], g / "g2_perfil_clusters.png")
    graficos.seleccion_k(r["evaluacion"], r["resumen"]["k"], g / "g3_seleccion_k.png")
    graficos.estabilidad_paises(r["tabla"], r["resumen"]["estabilidad_ari_medio"], g / "g4_estabilidad_paises.png")
    return tablas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origen", choices=["duckdb", "bigquery"], default="duckdb")
    ap.add_argument("--duckdb", type=Path, default=AQUI.parent / "fase2_datos_reales" / "cafe.duckdb")
    ap.add_argument("--proyecto")
    ap.add_argument("--dataset", default="cafe_global")
    ap.add_argument("--destino", nargs="*", choices=["duckdb", "bigquery"], default=[],
                    help="dónde cargar las tablas de resultados (por defecto, solo archivos)")
    ap.add_argument("--k", type=int, help="forzar k en vez de elegirlo con el criterio")
    ap.add_argument("--salida", type=Path, default=AQUI / "outputs")
    a = ap.parse_args()
    if (a.origen == "bigquery" or "bigquery" in a.destino) and not a.proyecto:
        sys.exit("Falta --proyecto (ID del proyecto de Google Cloud)")

    mart = datos.leer_mart_bigquery(a.proyecto, a.dataset) if a.origen == "bigquery" else datos.leer_mart_duckdb(a.duckdb)
    r = ejecutar(mart, a.k)
    tablas = guardar(r, a.salida)

    print(json.dumps({k: v for k, v in r["resumen"].items() if k != "sensibilidad_umbral"}, indent=2, ensure_ascii=False))
    print(r["evaluacion"].round(3).to_string(index=False))
    for c, nombre in r["nombres"].items():
        miembros = sorted(r["tabla"].loc[r["tabla"]["cluster"] == c, "iso3"])
        print(f"[{c}] {nombre} ({len(miembros)}): {', '.join(miembros)}")
    for destino in a.destino:
        print(f"Cargando en {destino} ...")
        if destino == "duckdb":
            salidas.cargar_duckdb(tablas, a.duckdb)
        else:
            salidas.cargar_bigquery(tablas, a.proyecto, a.dataset)


if __name__ == "__main__":
    main()
