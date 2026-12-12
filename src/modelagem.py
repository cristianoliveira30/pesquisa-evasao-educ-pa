"""Análise 3: modelagem preditiva de alto risco de abandono (t+1) e métricas de fairness.

Uso: python -m src.modelagem
Saída: reports/tables/03_*.csv, models/03_*.joblib, data/processed/03_predicoes.parquet

Decisões (docs/decisoes.md, 2026-12-11):
  - Desfecho binário: escola no QUARTIL SUPERIOR de abandono em t+1, calculado por ano e etapa (top 25%).
    Sensibilidade: corte absoluto de 10%.
  - Etapas: EF-AF e EM, modeladas em separado.
  - Nenhuma rede excluída; métricas também por recorte de rede (geral, pública, privada, estadual/federal).
  - Divisão temporal (sem vazamento): treino desfecho 2016–2018, validação/teste principal 2019.
    Robustez temporal: modelo treinado em 2016–2019 avaliado em 2022 (features da pandemia) e 2023–24 (regime novo).
  - Atributos sensíveis (localização, loc. diferenciada, rede) ficam FORA das features no modelo principal
    (variante 'com_sensiveis' para comparação). Variáveis municipais do IBGE entram como contexto.
"""
import joblib
import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame, false_positive_rate, selection_rate, true_positive_rate
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from src.config import DATA_INTERIM, DATA_PROCESSED, ROOT, ROTULO_PRIVADA, SEED, TABLES

MODELS = ROOT / "models"
ETAPAS = {"EF-AF": ("af", "QT_MAT_FUND_AF"), "EM": ("em", "QT_MAT_MED")}
TREINO, TESTE = [2016, 2017, 2018], [2019]
ROBUSTEZ = {"2022 (features pandemia)": [2022], "2023–24 (regime novo)": [2023, 2024]}
B = 300
RNG = np.random.default_rng(SEED)

INFRA = ["IN_AGUA_POTAVEL", "IN_ENERGIA_REDE_PUBLICA", "IN_ESGOTO_REDE_PUBLICA", "IN_BANHEIRO", "IN_BIBLIOTECA",
         "IN_LABORATORIO_INFORMATICA", "IN_INTERNET", "IN_QUADRA_ESPORTES", "IN_ALIMENTACAO"]
QT = ["QT_MAT_BAS", "QT_MAT_FUND_AI", "QT_MAT_FUND_AF", "QT_MAT_MED", "QT_SALAS_UTILIZADAS", "QT_DOC_BAS",
      "QT_TUR_BAS", "pct_raca_nd"]
HIST = ["t_aprov_af", "t_reprov_af", "t_aband_af", "t_aprov_em", "t_reprov_em", "t_aband_em", "t_tdi_af", "t_tdi_em"]
IBGE = ["densidade", "pct_pop_rural", "pct_alfabetizados_15mais", "log_pib_pc", "pct_indigena", "pct_quilombola"]
SENSIVEIS = ["localizacao", "loc_diferenciada", "dependencia", "IN_EDUCACAO_INDIGENA"]
NUM = INFRA + QT + HIST + IBGE


def recorte_rede(dep):
    return {"Estadual": "Estadual/Federal", "Federal": "Estadual/Federal", "Municipal": "Municipal",
            ROTULO_PRIVADA: ROTULO_PRIVADA}[dep]


def carregar():
    d = pd.read_parquet(DATA_PROCESSED / "painel_escola_ano.parquet")
    ib = pd.read_parquet(DATA_INTERIM / "ibge_municipios_pa.parquet")
    ib["log_pib_pc"] = np.log(ib.pib_per_capita_2022)
    d = d.merge(ib[["CO_MUNICIPIO"] + [c for c in IBGE if c != "log_pib_pc"] + ["log_pib_pc"]],
                on="CO_MUNICIPIO", how="left")
    d["pct_raca_nd"] = d.QT_MAT_BAS_ND / d.QT_MAT_BAS.replace(0, np.nan)
    for c in INFRA + ["IN_EDUCACAO_INDIGENA"]:
        d[c] = d[c].astype(float)
    d["vuln_mun"] = d.CO_MUNICIPIO.map(ib.set_index("CO_MUNICIPIO").vuln_mun)  # mesmo índice da Análise 2
    d["rede_grupo"] = d.dependencia.map(recorte_rede)
    d["publica"] = np.where(d.dependencia == ROTULO_PRIVADA, ROTULO_PRIVADA, "Pública")
    return d


def rotular(d, etapa):
    sfx, mat = ETAPAS[etapa]
    y = f"y_aband_{sfx}"
    d = d[d[y].notna()].copy()
    corte = d.groupby("ano_desfecho")[y].transform(lambda s: s.quantile(.75))
    # top 25%: estritamente acima do p75 garante que escolas com abandono 0 nunca são positivas
    d["alvo"] = ((d[y] > corte) & (d[y] > 0)).astype(int)
    d["alvo_abs10"] = (d[y] >= 10).astype(int)
    d["corte_p75"] = corte
    d["porte"] = pd.cut(d[mat].fillna(0), [-1, 19, 49, 99, 1e9], labels=["<20", "20–49", "50–99", "100+"]).astype(str)
    return d


def modelos():
    return {
        "LogReg": LogisticRegression(max_iter=2000, class_weight="balanced", C=0.5),
        "RandomForest": RandomForestClassifier(n_estimators=400, min_samples_leaf=5, class_weight="balanced_subsample",
                                               n_jobs=-1, random_state=SEED),
        "XGBoost": XGBClassifier(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=.8,
                                 colsample_bytree=.8, eval_metric="logloss", n_jobs=-1, random_state=SEED),
    }


def pipeline(est, com_sensiveis, features=None):
    num = Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)), ("esc", StandardScaler())])
    transf = [("num", num, features or NUM)]
    if com_sensiveis:
        transf.append(("cat", OneHotEncoder(handle_unknown="ignore"), SENSIVEIS[:3]))
    return Pipeline([("prep", ColumnTransformer(transf)), ("mod", est)])


def decidir(score, anos, taxa=.25):
    """Classifica como alto risco a fração `taxa` de maiores escores DE CADA ANO (mesma taxa do rótulo)."""
    s = pd.Series(score, index=anos.index)
    return (s > s.groupby(anos).transform(lambda x: x.quantile(1 - taxa))).astype(int).values


def desempenho(y, p, score):
    return dict(n=len(y), positivos=int(y.sum()), auc=roc_auc_score(y, score) if y.nunique() > 1 else np.nan,
                pr_auc=average_precision_score(y, score) if y.sum() else np.nan,
                precisao=precision_score(y, p, zero_division=0), recall=recall_score(y, p, zero_division=0),
                f1=f1_score(y, p, zero_division=0))


GRUPOS = {"localizacao": "Localização", "loc_diferenciada": "Loc. diferenciada", "rede_grupo": "Rede",
          "vuln_mun": "Contexto municipal (IBGE)", "porte": "Porte"}


def fairness(y, p, d):
    linhas, por_grupo = [], []
    for g, rot in GRUPOS.items():
        sf = d[g].values
        ok = pd.Series(sf).map(pd.Series(sf).value_counts()) >= 20  # grupos com n<20 só descritivos
        mf = MetricFrame(metrics={"n": lambda a, b: len(a), "base_rate": lambda a, b: a.mean(),
                                  "selection_rate": selection_rate, "TPR": true_positive_rate,
                                  "FPR": false_positive_rate},
                         y_true=y, y_pred=p, sensitive_features=sf)
        por_grupo.append(mf.by_group.reset_index().rename(columns={"sensitive_feature_0": "grupo"}).assign(dimensao=rot))
        yy, pp, ss = y[ok.values], p[ok.values], sf[ok.values]
        # IC bootstrap do EOD (diferença máx. de TPR entre grupos), reamostrando escolas-ano
        cod = pd.factorize(ss)[0]
        k = cod.max() + 1
        i = RNG.integers(0, len(yy), (B, len(yy)))  # B réplicas vetorizadas
        pos = yy[i] == 1
        tp = np.stack([((cod[i] == j) & pos & (pp[i] == 1)).sum(1) for j in range(k)], 1)
        np_ = np.stack([((cod[i] == j) & pos).sum(1) for j in range(k)], 1)
        tpr_b = np.where(np_ >= 5, tp / np.maximum(np_, 1), np.nan)
        boots = np.nanmax(tpr_b, 1) - np.nanmin(tpr_b, 1)
        # TPR só onde o grupo tem >=5 positivos; FPR só onde tem >=5 negativos (evita TPR=0 artificial
        # em grupos sem nenhum positivo, ex.: Particular/Privada quase nunca está no top 25%)
        t = pd.DataFrame({"y": yy, "p": pp, "g": ss})
        tpr = t[t.y == 1].groupby("g").p.agg(["mean", "size"]).query("size >= 5")["mean"]
        fpr = t[t.y == 0].groupby("g").p.agg(["mean", "size"]).query("size >= 5")["mean"]
        eod = tpr.max() - tpr.min() if len(tpr) > 1 else np.nan
        fpd = fpr.max() - fpr.min() if len(fpr) > 1 else np.nan
        sel = t.groupby("g").p.mean()
        linhas.append(dict(dimensao=rot, grupos=len(sel), DPD=sel.max() - sel.min(),
                           EOD=eod, EOD_lo=np.nanpercentile(boots, 2.5) if len(tpr) > 1 else np.nan,
                           EOD_hi=np.nanpercentile(boots, 97.5) if len(tpr) > 1 else np.nan,
                           FPR_diff=fpd, EqOdds=np.nanmax([eod, fpd]) if len(tpr) > 1 else np.nan,
                           base_rate_diff=pd.Series(yy).groupby(ss).mean().pipe(lambda s: s.max() - s.min())))
    return pd.DataFrame(linhas), pd.concat(por_grupo)


def avaliar(nome, pipe, te, etapa, cenario, variante, alvo="alvo"):
    score = pipe.predict_proba(te)[:, 1]
    p = decidir(score, te.ano_desfecho)
    y = te[alvo].values
    perf, fair, grp = [], [], []
    recortes = {"Geral": te.index == te.index, "Pública": (te.publica == "Pública").values,
                ROTULO_PRIVADA: (te.publica == ROTULO_PRIVADA).values,
                "Estadual/Federal": (te.rede_grupo == "Estadual/Federal").values,
                "Municipal": (te.rede_grupo == "Municipal").values}
    meta = dict(etapa=etapa, cenario=cenario, variante=variante, modelo=nome, alvo=alvo)
    for rec, m in recortes.items():
        if m.sum() < 30 or y[m].sum() < 5:
            continue
        perf.append({**meta, "recorte": rec, **desempenho(pd.Series(y[m]), p[m], score[m])})
    f, g = fairness(y, p, te)
    fair.append(f.assign(**meta))
    grp.append(g.assign(**meta))
    return perf, fair, grp, score, p


def main():
    MODELS.mkdir(exist_ok=True)
    base = carregar()
    perf, fair, grp, preds = [], [], [], []
    for etapa in ETAPAS:
        d = rotular(base, etapa)
        for variante in ["sem_sensiveis", "com_sensiveis"]:
            for nome, est in modelos().items():
                # 1) principal: treino 2016–18, teste 2019
                tr, te = d[d.ano_desfecho.isin(TREINO)], d[d.ano_desfecho.isin(TESTE)]
                pipe = pipeline(est, variante == "com_sensiveis").fit(tr, tr.alvo)
                a, b, c, score, p = avaliar(nome, pipe, te, etapa, "Teste 2019", variante)
                perf += a; fair += b; grp += c
                if variante == "sem_sensiveis":
                    preds.append(te[["escola", "ano_desfecho", "alvo"] + list(GRUPOS)].assign(
                        etapa=etapa, modelo=nome, score=score, pred=p))
                    # sensibilidade: rótulo absoluto ≥10%
                    pa = pipeline(est, False).fit(tr, tr.alvo_abs10)
                    sc = pa.predict_proba(te)[:, 1]
                    pd10 = decidir(sc, te.ano_desfecho, te.alvo_abs10.mean())  # mesma regra para os 3 modelos
                    perf.append(dict(etapa=etapa, cenario="Teste 2019", variante=variante, modelo=nome,
                                     alvo="alvo_abs10", recorte="Geral",
                                     **desempenho(te.alvo_abs10, pd10, sc)))
                    ff, _ = fairness(te.alvo_abs10.values, pd10, te)
                    fair.append(ff.assign(etapa=etapa, cenario="Teste 2019", variante=variante, modelo=nome,
                                          alvo="alvo_abs10"))
                    # 2) robustez temporal: treino 2016–19
                    tr2 = d[d.ano_desfecho.isin(TREINO + TESTE)]
                    pipe2 = pipeline(modelos()[nome], False).fit(tr2, tr2.alvo)
                    joblib.dump(pipe2, MODELS / f"03_{etapa}_{nome}.joblib")
                    joblib.dump(pipe, MODELS / f"03_{etapa}_{nome}_treino2016_18.joblib")
                    for cen, anos in ROBUSTEZ.items():
                        a, b, c, _, _ = avaliar(nome, pipe2, d[d.ano_desfecho.isin(anos)], etapa, cen, variante)
                        perf += a; fair += b; grp += c
            print(etapa, variante, "ok")
    pd.DataFrame(perf).to_csv(TABLES / "03_desempenho.csv", index=False)
    pd.concat(fair).to_csv(TABLES / "03_fairness.csv", index=False)
    pd.concat(grp).to_csv(TABLES / "03_fairness_por_grupo.csv", index=False)
    pd.concat(preds).to_parquet(DATA_PROCESSED / "03_predicoes.parquet", index=False)
    cortes = pd.concat([rotular(base, e).groupby("ano_desfecho").agg(corte_p75=("corte_p75", "first"),
                        n=("alvo", "size"), positivos=("alvo", "sum")).assign(etapa=e) for e in ETAPAS])
    cortes.to_csv(TABLES / "03_cortes_alvo.csv")


if __name__ == "__main__":
    main()
