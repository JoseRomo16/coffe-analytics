"""K-means de países: elección de k, ajuste, estabilidad, contraste con Ward y perfil de clusters."""
import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_samples, silhouette_score

from . import config as C


def _kmeans(z, k: int, semilla: int = C.SEMILLA, n_init: int = C.N_INIT) -> KMeans:
    return KMeans(n_clusters=k, n_init=n_init, random_state=semilla).fit(z)


def evaluar_k(z: pd.DataFrame, ks=C.K_RANGO) -> pd.DataFrame:
    filas = []
    for k in ks:
        km = _kmeans(z, k)
        tamanos = np.bincount(km.labels_, minlength=k)
        filas.append({"k": k, "inercia": km.inertia_, "silueta": silhouette_score(z, km.labels_),
                      "davies_bouldin": davies_bouldin_score(z, km.labels_),
                      "tamano_min": int(tamanos.min()), "tamano_max": int(tamanos.max())})
    return pd.DataFrame(filas)


def elegir_k(evaluacion: pd.DataFrame) -> int:
    """Silueta máxima entre los k sin clusters diminutos; a menos de TOLERANCIA_SILUETA del mejor, gana el menor
    Davies-Bouldin (mejor separación entre clusters). Los números deciden, no la preferencia por un k."""
    validos = evaluacion[evaluacion["tamano_min"] >= C.MIN_TAMANO_CLUSTER]
    if validos.empty:
        raise ValueError(f"Ningún k tiene todos los clusters con al menos {C.MIN_TAMANO_CLUSTER} países")
    cerca = validos[validos["silueta"] >= validos["silueta"].max() - C.TOLERANCIA_SILUETA]
    return int(cerca.sort_values(["davies_bouldin", "k"]).iloc[0]["k"])


def ajustar(z: pd.DataFrame, k: int) -> dict:
    km = _kmeans(z, k)
    # se renumeran los clusters por tamaño descendente para que 0 sea siempre el mayor (etiquetas reproducibles)
    orden = np.argsort(-np.bincount(km.labels_, minlength=k), kind="stable")
    mapa = {viejo: nuevo for nuevo, viejo in enumerate(orden)}
    etiquetas = pd.Series(km.labels_, index=z.index).map(mapa).rename("cluster")
    centros = pd.DataFrame(km.cluster_centers_[orden], columns=z.columns)
    dist = np.linalg.norm(z.values - centros.values[etiquetas.values], axis=1)
    sil = pd.Series(silhouette_samples(
        z, etiquetas), index=z.index, name="silueta")
    return {"etiquetas": etiquetas, "centros_z": centros,
            "distancia_centroide": pd.Series(dist, index=z.index, name="distancia_centroide"),
            "silueta_pais": sil, "inercia": km.inertia_}


def estabilidad(z: pd.DataFrame, etiquetas: pd.Series, k: int, n: int = C.N_REMUESTREOS,
                fraccion: float = C.FRACCION_REMUESTREO, semilla: int = C.SEMILLA) -> dict:
    """Remuestreo sin reemplazo. Devuelve el ARI promedio contra la solución de referencia (1 = idéntica) y,
    por país, la fracción de veces que quedó junto a sus compañeros de cluster de referencia."""
    rng = np.random.default_rng(semilla)
    m = len(z)
    tam = max(k + 1, int(round(fraccion * m)))
    juntos = np.zeros((m, m))
    vistos = np.zeros((m, m))
    aris = []
    ref = etiquetas.values
    for _ in range(n):
        idx = np.sort(rng.choice(m, size=tam, replace=False))
        lab = _kmeans(z.iloc[idx], k, semilla=int(rng.integers(1_000_000)), n_init=10).labels_
        aris.append(adjusted_rand_score(ref[idx], lab))
        mismo = lab[:, None] == lab[None, :]
        juntos[np.ix_(idx, idx)] += mismo
        vistos[np.ix_(idx, idx)] += 1
    coasoc = np.divide(juntos, vistos, out=np.zeros_like(juntos), where=vistos > 0)
    misma_ref = ref[:, None] == ref[None, :]
    np.fill_diagonal(misma_ref, False)
    por_pais = np.array([coasoc[i, misma_ref[i]].mean() if misma_ref[i].any() else np.nan for i in range(m)])
    return {"ari_medio": float(np.mean(aris)), "ari_p10": float(np.percentile(aris, 10)),
            "por_pais": pd.Series(por_pais, index=z.index, name="estabilidad_pais"), "coasociacion": coasoc}


def contraste_ward(z: pd.DataFrame, etiquetas: pd.Series, k: int) -> dict:
    ward = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(z)
    return {"ari_kmeans_vs_ward": float(adjusted_rand_score(etiquetas.values, ward)),
            "etiquetas_ward": pd.Series(ward, index=z.index, name="cluster_ward")}


def perfil(segmentables: pd.DataFrame, etiquetas: pd.Series) -> pd.DataFrame:
    """Mediana de cada variable en UNIDADES ORIGINALES por cluster (lo que se interpreta y se nombra)."""
    d = segmentables.set_index("iso3")[list(C.VARIABLES)].join(etiquetas)
    tabla = d.groupby("cluster").median()
    tabla.insert(0, "n_paises", d.groupby("cluster").size())
    return tabla


def sensibilidad(mart: pd.DataFrame, etiquetas_base: pd.Series, k: int, umbrales=(5_000, 20_000)) -> pd.DataFrame:
    """Repite todo el flujo con otro umbral de producción y compara con la solución base en los países comunes."""
    from . import preparacion
    filas = []
    for u in umbrales:
        p = preparacion.preparar(mart, umbral_t=u)
        et = ajustar(p["z"], k)["etiquetas"]
        comunes = et.index.intersection(etiquetas_base.index)
        filas.append({"umbral_t": u, "n_paises": len(et), "n_comunes": len(comunes),
                      "ari_vs_base": float(adjusted_rand_score(etiquetas_base[comunes], et[comunes]))})
    return pd.DataFrame(filas)
