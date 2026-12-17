"""Análisis complementarios para el informe técnico-ejecutivo: calidad de datos, VIF, alternativas (GMM, DBSCAN, Ward),
pruebas de diferencia entre segmentos, reglas de asignación y robustez. Todo se calcula aquí; el informe solo cita
lo que sale de este script.

    python analisis_informe.py            # escribe outputs/informe/*.csv y outputs/informe/resumen_informe.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from scipy import stats  # noqa: E402
from sklearn.cluster import DBSCAN, KMeans  # noqa: E402
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, silhouette_score  # noqa: E402
from sklearn.mixture import GaussianMixture  # noqa: E402
from sklearn.model_selection import LeaveOneOut, cross_val_predict  # noqa: E402
from sklearn.tree import DecisionTreeClassifier, export_text  # noqa: E402

import run_segmentacion  # noqa: E402
from seg import config as C  # noqa: E402
from seg import datos, modelo, preparacion  # noqa: E402


def vif(z: pd.DataFrame) -> pd.Series:
    out = {}
    for c in z.columns:
        y, X = z[c].values, np.delete(z.values, list(z.columns).index(c), axis=1)
        X1 = np.column_stack([np.ones(len(X)), X])
        res = y - X1 @ np.linalg.lstsq(X1, y, rcond=None)[0]
        r2 = 1 - res.var() / y.var()
        out[c] = 1 / (1 - r2)
    return pd.Series(out, name="vif")


def main() -> None:
    sal = AQUI / "outputs" / "informe"
    sal.mkdir(parents=True, exist_ok=True)
    mart = datos.leer_mart_duckdb(AQUI.parent / "fase2_datos_reales" / "cafe.duckdb")
    r = run_segmentacion.ejecutar(mart)
    prep, z, k = r["prep"], r["prep"]["z"], r["resumen"]["k"]
    seg, trans = prep["segmentables"], prep["transformada"]
    et = r["ajuste"]["etiquetas"]
    res: dict = {"k": k, "n": len(z)}

    # ---- 1. calidad de datos del mart
    vars_ = list(C.VARIABLES)
    cal = pd.DataFrame({
        "nulos_mart_116": mart[vars_].isna().sum(),
        "nulos_con_prod_ge_10000": mart[mart["produccion_media_5a_t"].fillna(0) >= C.UMBRAL_PRODUCCION_T][vars_].isna().sum(),
    })
    cal.to_csv(sal / "calidad_nulos.csv", encoding="utf-8-sig")
    res["mart_filas"] = len(mart)
    res["iso3_duplicados"] = int(mart["iso3"].duplicated().sum())
    res["embudo_exclusion"] = (prep["excluidos"]["motivo_exclusion"].str.replace(r"[\d,\.]+", "N", regex=True)
                               .value_counts().to_dict())
    res["excluidos_con_prod_ge_umbral"] = prep["excluidos"].loc[
        prep["excluidos"]["produccion_media_5a_t"].fillna(0) >= C.UMBRAL_PRODUCCION_T, "iso3"].tolist()

    # ---- 2. descriptivos, asimetría y curtosis (antes y después de transformar)
    desc = seg[vars_].describe().T[["mean", "50%", "std", "min", "max"]]
    desc["asimetria_original"] = seg[vars_].skew()
    desc["curtosis_original"] = seg[vars_].kurt()
    desc["asimetria_transformada"] = trans.skew()
    desc["curtosis_transformada"] = trans.kurt()
    desc.to_csv(sal / "descriptivos.csv", encoding="utf-8-sig")

    # ---- 3. correlaciones y VIF (incluye el área, que se excluyó del modelo)
    corr = trans.corr()
    corr.to_csv(sal / "correlaciones.csv", encoding="utf-8-sig")
    area = np.log10(seg["area_media_5a_ha"])
    res["corr_area_vs_produccion_log"] = float(np.corrcoef(area, trans["produccion_media_5a_t"])[0, 1])
    res["corr_area_vs_produccion_original"] = float(seg["area_media_5a_ha"].corr(seg["produccion_media_5a_t"]))
    zc = z.copy()
    v = vif(zc)
    v.to_csv(sal / "vif.csv", encoding="utf-8-sig")
    zc["area_log10"] = (area.values - area.mean()) / area.std(ddof=0)
    pd.concat([v.rename("vif_modelo_7"), vif(zc).rename("vif_con_area")], axis=1).to_csv(sal / "vif.csv", encoding="utf-8-sig")
    pares = corr.where(np.triu(np.ones(corr.shape), 1).astype(bool)).stack()
    res["corr_mayores"] = {f"{a} ~ {b}": round(float(x), 3) for (a, b), x in pares.reindex(pares.abs().sort_values(ascending=False).index).head(4).items()}

    # ---- 4. métricas por k (+ Calinski-Harabasz)
    ev = r["evaluacion"].copy()
    ev["calinski_harabasz"] = [calinski_harabasz_score(z, KMeans(kk, n_init=C.N_INIT, random_state=C.SEMILLA).fit_predict(z))
                               for kk in ev["k"]]
    ev["elegido"] = ev["k"] == k
    ev.to_csv(sal / "metricas_por_k.csv", index=False, encoding="utf-8-sig")

    # ---- 5. estabilidad ante semillas (n_init=1, para que la semilla importe) y ante remuestreo
    base = KMeans(k, n_init=C.N_INIT, random_state=C.SEMILLA).fit_predict(z)
    aris_sem = [adjusted_rand_score(base, KMeans(k, n_init=1, init="k-means++", random_state=s).fit_predict(z)) for s in range(100)]
    res["semillas_ari_medio"] = float(np.mean(aris_sem))
    res["semillas_ari_min"] = float(np.min(aris_sem))
    res["semillas_pct_identicas"] = float(np.mean(np.array(aris_sem) > 0.999))
    res["remuestreo_ari_medio"] = r["resumen"]["estabilidad_ari_medio"]
    res["remuestreo_ari_p10"] = r["resumen"]["estabilidad_ari_p10"]
    estab_k = []
    for kk in range(2, 7):
        ajk = modelo.ajustar(z, kk)
        e = modelo.estabilidad(z, ajk["etiquetas"], kk, n=100)
        estab_k.append({"k": kk, "ari_remuestreo": e["ari_medio"]})
    pd.DataFrame(estab_k).to_csv(sal / "estabilidad_por_k.csv", index=False, encoding="utf-8-sig")

    # ---- 6. alternativas
    alt = []
    gm_bic = []
    for kk in range(2, 7):
        gm = GaussianMixture(kk, covariance_type="diag", n_init=10, random_state=C.SEMILLA).fit(z)
        gm_bic.append({"k": kk, "bic": gm.bic(z)})
    gm_bic = pd.DataFrame(gm_bic)
    k_gm = int(gm_bic.sort_values("bic").iloc[0]["k"])
    lab_gm_k = GaussianMixture(k, covariance_type="diag", n_init=10, random_state=C.SEMILLA).fit_predict(z)
    lab_gm_bic = GaussianMixture(k_gm, covariance_type="diag", n_init=10, random_state=C.SEMILLA).fit_predict(z)
    alt.append({"metodo": f"GMM (diagonal), k = {k} fijo", "n_clusters": k, "ari_vs_kmeans": adjusted_rand_score(base, lab_gm_k)})
    alt.append({"metodo": f"GMM (diagonal), k por BIC = {k_gm}", "n_clusters": k_gm, "ari_vs_kmeans": adjusted_rand_score(base, lab_gm_bic)})
    ward = r["ward"]["ari_kmeans_vs_ward"]
    alt.append({"metodo": f"Jerárquico Ward, k = {k}", "n_clusters": k, "ari_vs_kmeans": ward})
    dist_k = np.sort(np.linalg.norm(z.values[:, None] - z.values[None, :], axis=2), axis=1)[:, 3]   # distancia al 3.º vecino
    for q in (50, 75, 90):
        eps = float(np.percentile(dist_k, q))
        lab = DBSCAN(eps=eps, min_samples=3).fit_predict(z)
        ncl = len(set(lab) - {-1})
        alt.append({"metodo": f"DBSCAN eps = P{q} de dist. al 3.er vecino ({eps:.2f}), min_samples = 3", "n_clusters": ncl,
                    "ruido": int((lab == -1).sum()),
                    "ari_vs_kmeans": adjusted_rand_score(base, lab) if ncl > 0 else np.nan})
    pd.DataFrame(alt).to_csv(sal / "alternativas.csv", index=False, encoding="utf-8-sig")
    gm_bic.to_csv(sal / "gmm_bic.csv", index=False, encoding="utf-8-sig")

    # ---- 7. diferencias entre segmentos (Kruskal-Wallis + épsilon² como tamaño de efecto)
    d = seg.set_index("iso3")[vars_].join(et)
    filas = []
    for c in vars_:
        grupos = [g[c].values for _, g in d.groupby("cluster")]
        h, p = stats.kruskal(*grupos)
        filas.append({"variable": c, "H": h, "p": p, "epsilon2": h / (len(d) - 1)})
    kw = pd.DataFrame(filas)
    kw["p_bonferroni"] = (kw["p"] * len(kw)).clip(upper=1)
    kw.to_csv(sal / "pruebas_segmentos.csv", index=False, encoding="utf-8-sig")

    # ---- 8. reglas de asignación (árbol poco profundo) y su fidelidad frente al modelo exacto
    X = seg.set_index("iso3")[vars_].loc[et.index]
    out = {}
    for prof in (1, 2, 3):
        arbol = DecisionTreeClassifier(max_depth=prof, min_samples_leaf=3, random_state=C.SEMILLA)
        pred_cv = cross_val_predict(arbol, X, et, cv=LeaveOneOut())
        arbol.fit(X, et)
        out[prof] = {"fidelidad_ajuste": float(arbol.score(X, et)), "fidelidad_loo": float((pred_cv == et.values).mean()),
                     "reglas": export_text(arbol, feature_names=vars_, decimals=3)}
    res["reglas"] = out
    nombres = r["nombres"]

    # ---- 9. robustez: reentrenar sin subconjuntos atípicos o sensibles
    def rean(mask_pais, etiqueta):
        sub = seg[~seg["iso3"].isin(mask_pais)]
        z2, _ = preparacion.escalar(preparacion.transformar(sub))
        l2 = modelo.ajustar(z2, k)["etiquetas"]
        com = l2.index.intersection(et.index)
        return {"escenario": etiqueta, "n": len(z2), "ari_vs_base": adjusted_rand_score(et[com], l2[com]),
                "silueta": float(silhouette_score(z2, l2))}
    rob = [rean(["BRA", "VNM"], "Sin los dos mayores productores (BRA, VNM)"),
           rean(list(seg.loc[seg["proporcion_exportada"] > 1, "iso3"]), "Sin países con exportado/producido > 1 (recortados)"),
           rean(list(C.PAISES_FOCO), "Sin los 4 países foco (COL, HND, GTM, PER)")]
    for s in r["sensibilidad"].itertuples():
        rob.append({"escenario": f"Umbral de producción {s.umbral_t:,.0f} t", "n": s.n_paises, "ari_vs_base": s.ari_vs_base})
    # sin una variable a la vez
    for v_ in vars_:
        sub = trans.drop(columns=[v_])
        z2, _ = preparacion.escalar(sub)
        l2 = modelo.ajustar(z2, k)["etiquetas"]
        rob.append({"escenario": f"Sin la variable {v_}", "n": len(z2), "ari_vs_base": adjusted_rand_score(et, l2.loc[et.index]),
                    "silueta": float(silhouette_score(z2, l2))})
    pd.DataFrame(rob).to_csv(sal / "robustez.csv", index=False, encoding="utf-8-sig")

    # ---- 10. tamaño de los segmentos en producción (para el escenario ilustrativo)
    tab = r["tabla"].merge(mart[["iso3", "produccion_media_5a_t"]], on="iso3")
    seg_t = tab[tab["segmentado"]].groupby("cluster_nombre").agg(
        paises=("iso3", "count"), produccion_t=("produccion_media_5a_t", "sum"))
    seg_t["pct_paises"] = seg_t["paises"] / seg_t["paises"].sum()
    seg_t["pct_produccion"] = seg_t["produccion_t"] / seg_t["produccion_t"].sum()
    seg_t.to_csv(sal / "peso_segmentos.csv", encoding="utf-8-sig")
    res["produccion_total_segmentada_t"] = float(seg_t["produccion_t"].sum())
    res["produccion_segmentada_pct_de_mundo_aprox"] = None
    mundo = mart["produccion_media_5a_t"].sum()
    res["produccion_segmentada_pct_del_mart"] = float(seg_t["produccion_t"].sum() / mundo)
    res["nombres"] = {int(a): b for a, b in nombres.items()}
    res["ordenes_pais_dist"] = r["tabla"][r["tabla"]["segmentado"]].nsmallest(3, "silueta_pais")[["iso3", "silueta_pais"]].round(3).to_dict("records")
    res["silueta_negativa"] = r["tabla"].loc[r["tabla"]["silueta_pais"] < 0, "iso3"].tolist()
    (sal / "resumen_informe.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print("listo:", sorted(p.name for p in sal.iterdir()))


if __name__ == "__main__":
    main()
