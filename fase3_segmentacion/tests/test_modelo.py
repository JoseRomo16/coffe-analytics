import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import adjusted_rand_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seg import modelo, preparacion  # noqa: E402

ARQUETIPOS = {   # tres tipos de país muy distintos (valores en unidades originales)
    0: dict(produccion_media_5a_t=2_000_000, rendimiento_medio_5a_t_ha=1.6, crecimiento_anual_compuesto_10a=0.02,
            coef_variacion_produccion_10a=0.10, proporcion_exportada=0.65, proporcion_arabica=0.60,
            consumo_interno_sobre_produccion=0.35),
    1: dict(produccion_media_5a_t=400_000, rendimiento_medio_5a_t_ha=0.9, crecimiento_anual_compuesto_10a=0.03,
            coef_variacion_produccion_10a=0.15, proporcion_exportada=0.95, proporcion_arabica=1.0,
            consumo_interno_sobre_produccion=0.07),
    2: dict(produccion_media_5a_t=40_000, rendimiento_medio_5a_t_ha=0.4, crecimiento_anual_compuesto_10a=-0.02,
            coef_variacion_produccion_10a=0.45, proporcion_exportada=0.80, proporcion_arabica=0.15,
            consumo_interno_sobre_produccion=1.2),
}


def mart_sintetico(por_grupo=10, seed=0) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(seed)
    filas, verdad = [], {}
    for g, base in ARQUETIPOS.items():
        for i in range(por_grupo):
            iso = f"G{g}{i:02d}"
            fila = {v: x * float(np.exp(rng.normal(0, 0.05))) if v in ("produccion_media_5a_t", "rendimiento_medio_5a_t_ha")
                    else x + rng.normal(0, 0.01) for v, x in base.items()}
            filas.append({"iso3": iso, "n_anios_fao": 5, **fila})
            verdad[iso] = g
    return pd.DataFrame(filas), pd.Series(verdad)


@pytest.fixture(scope="module")
def prep():
    mart, verdad = mart_sintetico()
    return mart, verdad, preparacion.preparar(mart)


def test_elige_k_3_y_recupera_los_grupos(prep):
    _, verdad, p = prep
    ev = modelo.evaluar_k(p["z"])
    assert modelo.elegir_k(ev) == 3
    ajuste = modelo.ajustar(p["z"], 3)
    assert adjusted_rand_score(verdad[ajuste["etiquetas"].index], ajuste["etiquetas"]) == pytest.approx(1.0)
    assert ev.set_index("k").loc[3, "silueta"] > 0.7


def test_etiquetas_ordenadas_por_tamano_y_reproducibles():
    mart, _ = mart_sintetico()
    mart = pd.concat([mart, mart_sintetico(por_grupo=3, seed=1)[0].assign(iso3=lambda d: "H" + d.iso3)])
    z = preparacion.preparar(mart)["z"]
    a, b = modelo.ajustar(z, 3), modelo.ajustar(z, 3)
    assert a["etiquetas"].equals(b["etiquetas"])
    tamanos = a["etiquetas"].value_counts().sort_index()
    assert list(tamanos) == sorted(tamanos, reverse=True)


def test_estabilidad_alta_con_grupos_claros(prep):
    _, _, p = prep
    aj = modelo.ajustar(p["z"], 3)
    est = modelo.estabilidad(p["z"], aj["etiquetas"], 3, n=30)
    assert est["ari_medio"] > 0.95
    assert est["por_pais"].min() > 0.9


def test_estabilidad_baja_con_ruido_puro():
    rng = np.random.default_rng(3)
    z = pd.DataFrame(rng.normal(size=(30, 7)), index=[f"P{i}" for i in range(30)])
    aj = modelo.ajustar(z, 3)
    est = modelo.estabilidad(z, aj["etiquetas"], 3, n=30)
    assert est["ari_medio"] < 0.7          # sin estructura real, los clusters no se sostienen
    assert modelo.evaluar_k(z).set_index("k").loc[3, "silueta"] < 0.25


def test_ward_coincide_y_perfil_en_unidades_originales(prep):
    mart, _, p = prep
    aj = modelo.ajustar(p["z"], 3)
    assert modelo.contraste_ward(p["z"], aj["etiquetas"], 3)["ari_kmeans_vs_ward"] == pytest.approx(1.0)
    perf = modelo.perfil(p["segmentables"], aj["etiquetas"])
    assert perf["n_paises"].sum() == 30 and set(perf["n_paises"]) == {10}
    assert perf["produccion_media_5a_t"].max() == pytest.approx(2_000_000, rel=0.15)   # unidades originales, no z


def test_elegir_k_descarta_clusters_diminutos():
    ev = pd.DataFrame({"k": [2, 3, 4], "silueta": [0.30, 0.50, 0.40], "davies_bouldin": [1.5, 1.0, 1.2],
                       "tamano_min": [5, 1, 4]})
    assert modelo.elegir_k(ev) == 4     # k=3 tiene el mejor puntaje pero un cluster de 1 país
    ev["tamano_min"] = 1
    with pytest.raises(ValueError):
        modelo.elegir_k(ev)


def test_elegir_k_desempata_por_davies_bouldin():
    ev = pd.DataFrame({"k": [2, 3], "silueta": [0.180, 0.178], "davies_bouldin": [1.75, 1.53], "tamano_min": [14, 6]})
    assert modelo.elegir_k(ev) == 3


def test_sensibilidad_al_umbral(prep):
    mart, _, p = prep
    base = modelo.ajustar(p["z"], 3)["etiquetas"]
    s = modelo.sensibilidad(mart, base, 3, umbrales=(5_000, 30_000, 100_000)).set_index("umbral_t")
    assert list(s.n_paises) == [30, 30, 20]          # 100.000 t deja fuera al grupo de 40.000 t
    assert s.loc[[5_000, 30_000], "ari_vs_base"].eq(1.0).all()   # umbrales que no cambian la muestra: misma solución
    assert s.loc[100_000, "n_comunes"] == 20          # la comparación usa solo los países presentes en ambas
