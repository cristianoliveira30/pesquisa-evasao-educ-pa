"""Relatório 04: Análise 4, explicabilidade (SHAP) e variáveis proxy.

Uso: python -m src.modelagem && python -m src.relatorios.r04_shap_proxies
Perguntas:
  1. Quais variáveis o modelo usa para prever alto risco? (SHAP global)
  2. Por que escolas rurais/vulneráveis recebem escores mais altos? (SHAP por grupo e por tipo de erro)
  3. Quais variáveis funcionam como proxy de atributos sensíveis? (quanto cada variável "revela" o grupo)
  4. Tirar famílias de variáveis reduz a disparidade de erro? A que custo? (ablação)
Modelo analisado: XGBoost sem atributos sensíveis, treino 2016–18, teste 2019 (o mesmo da Análise 3).
"""
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_predict
from xgboost import XGBClassifier

from src import modelagem as M
from src.config import FIGURES, ROOT, SEED, TABLES
from src.relatorios.formato import milhar, n_pct
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "04_shap_proxies.pdf"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
f2 = lambda x: "–" if pd.isna(x) else f"{x:.2f}".replace(".", ",")
f3 = lambda x: "–" if pd.isna(x) else f"{x:.3f}".replace(".", ",")

FAMILIA = {**{c: "Histórico de rendimento" for c in M.HIST}, **{c: "Porte e matrícula" for c in M.QT},
           **{c: "Infraestrutura" for c in M.INFRA}, **{c: "Contexto municipal (IBGE)" for c in M.IBGE}}
FAMILIA["pct_raca_nd"] = "Registro (raça não declarada)"
ROTULO = {"t_aband_af": "abandono EF-AF (t)", "t_aband_em": "abandono EM (t)", "t_reprov_af": "reprovação EF-AF (t)",
          "t_reprov_em": "reprovação EM (t)", "t_aprov_af": "aprovação EF-AF (t)", "t_aprov_em": "aprovação EM (t)",
          "t_tdi_af": "distorção EF-AF (t)", "t_tdi_em": "distorção EM (t)", "QT_MAT_BAS": "matrículas educ. básica",
          "QT_MAT_FUND_AI": "matrículas EF-AI", "QT_MAT_FUND_AF": "matrículas EF-AF", "QT_MAT_MED": "matrículas EM",
          "QT_SALAS_UTILIZADAS": "salas utilizadas", "QT_DOC_BAS": "docentes", "QT_TUR_BAS": "turmas",
          "pct_raca_nd": "% raça não declarada", "densidade": "densidade demográfica (mun.)",
          "pct_pop_rural": "% pop. rural (mun.)", "pct_alfabetizados_15mais": "% alfabetizados (mun.)",
          "log_pib_pc": "log PIB per capita (mun.)", "pct_indigena": "% indígena (mun.)",
          "pct_quilombola": "% quilombola (mun.)", "IN_AGUA_POTAVEL": "água potável",
          "IN_ENERGIA_REDE_PUBLICA": "energia da rede", "IN_ESGOTO_REDE_PUBLICA": "esgoto da rede",
          "IN_BANHEIRO": "banheiro", "IN_BIBLIOTECA": "biblioteca", "IN_LABORATORIO_INFORMATICA": "lab. informática",
          "IN_INTERNET": "internet", "IN_QUADRA_ESPORTES": "quadra", "IN_ALIMENTACAO": "alimentação"}
SENS = {"Rural": lambda d: d.localizacao == "Rural", "Terra indígena": lambda d: d.loc_diferenciada == "Terra indígena",
        "Quilombola": lambda d: d.loc_diferenciada == "Quilombola", "Municipal": lambda d: d.dependencia == "Municipal",
        "Município T3 (IBGE)": lambda d: d.vuln_mun == "T3 maior vuln."}
ABLACAO = {"Todas": [], "−IBGE": M.IBGE, "−infra": M.INFRA, "−porte": M.QT,
           "−IBGE−infra−porte": M.IBGE + M.INFRA + M.QT, "−histórico": M.HIST}


def nome_original(n):
    """'num__missingindicator_t_aband_em' -> 't_aband_em' (indicadores de ausente contam na mesma variável)."""
    return n.split("__", 1)[1].replace("missingindicator_", "")


def shap_etapa(base, etapa):
    d = M.rotular(base, etapa)
    te = d[d.ano_desfecho.isin(M.TESTE)].reset_index(drop=True)
    pipe = joblib.load(M.MODELS / f"03_{etapa}_XGBoost_treino2016_18.joblib")
    X = pipe["prep"].transform(te)
    sv = shap.TreeExplainer(pipe["mod"]).shap_values(X)
    nomes = [nome_original(n) for n in pipe["prep"].get_feature_names_out()]
    S = pd.DataFrame(sv, columns=nomes).T.groupby(level=0).sum().T  # soma variável + indicador de ausente
    score = pipe.predict_proba(te)[:, 1]
    te["score"], te["pred"] = score, M.decidir(score, te.ano_desfecho)
    te["erro"] = np.select([(te.alvo == 1) & (te.pred == 1), (te.alvo == 0) & (te.pred == 1),
                            (te.alvo == 1) & (te.pred == 0)], ["VP", "FP", "FN"], "VN")
    return te, S


def importancia(S):
    imp = S.abs().mean().sort_values(ascending=False)
    return pd.DataFrame({"variável": imp.index, "rótulo": imp.index.map(lambda c: ROTULO.get(c, c)),
                         "família": imp.index.map(FAMILIA), "SHAP médio |abs|": imp.values,
                         "% do total": imp.values / imp.sum() * 100})


def proxies(te, imp):
    """Força de proxy: AUC de cada variável sozinha para separar o grupo sensível (0,5 = nada; 1 = perfeito),
    e AUC de um XGBoost com TODAS as features (validação cruzada 5 dobras)."""
    linhas, total = [], {}
    X = te[M.NUM]
    for g, f in SENS.items():
        y = f(te).astype(int)
        if y.sum() < 20:
            continue
        for c in M.NUM:
            x = te[c].fillna(te[c].median())
            a = roc_auc_score(y, x) if x.nunique() > 1 else .5
            linhas.append(dict(grupo=g, variavel=c, auc_proxy=max(a, 1 - a)))
        p = cross_val_predict(XGBClassifier(n_estimators=200, max_depth=4, learning_rate=.05, random_state=SEED,
                                            n_jobs=-1), X, y, cv=5, method="predict_proba")[:, 1]
        total[g] = (roc_auc_score(y, p), int(y.sum()), len(y))
    t = pd.DataFrame(linhas).merge(imp[["variável", "% do total"]].rename(columns={"variável": "variavel"}), how="left")
    return t, total


def ablacao(base, etapa):
    d = M.rotular(base, etapa)
    tr, te = d[d.ano_desfecho.isin(M.TREINO)], d[d.ano_desfecho.isin(M.TESTE)]
    linhas = []
    for nome, fora in ABLACAO.items():
        feats = [c for c in M.NUM if c not in fora]
        pipe = M.pipeline(M.modelos()["XGBoost"], False, feats).fit(tr, tr.alvo)
        s = pipe.predict_proba(te)[:, 1]
        p = M.decidir(s, te.ano_desfecho)
        fr, _ = M.fairness(te.alvo.values, p, te)
        fr = fr.set_index("dimensao")
        linhas.append({"etapa": etapa, "cenário": nome, "nº features": len(feats), "AUC": roc_auc_score(te.alvo, s),
                       **{f"EOD {k}": fr.loc[k, "EOD"] for k in ["Localização", "Rede", "Contexto municipal (IBGE)", "Porte"]},
                       **{f"DPD {k}": fr.loc[k, "DPD"] for k in ["Localização"]}})
    return pd.DataFrame(linhas)


# ------------------------------------------------------------------ figuras
def fig_importancia(imps):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.4))
    cores = {"Histórico de rendimento": "#08519c", "Porte e matrícula": "#fd8d3c", "Infraestrutura": "#74c476",
             "Contexto municipal (IBGE)": "#9e9ac8", "Registro (raça não declarada)": "#969696"}
    for ax, (et, imp) in zip(axs, imps.items()):
        s = imp.head(12).iloc[::-1]
        ax.barh(s["rótulo"], s["SHAP médio |abs|"], color=[cores[f] for f in s["família"]])
        ax.set_title(f"{et}: 12 variáveis mais importantes", fontsize=10)
        ax.tick_params(axis="y", labelsize=7.5)
        ax.set_xlabel("média de |SHAP| (log-odds)")
    axs[1].legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in cores.values()], cores, fontsize=6.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_importancia.png", dpi=150)
    return fig


def contrib_familia(te, S, col, ordem):
    fam = S.T.groupby(S.columns.map(FAMILIA)).sum().T
    return fam.groupby(te[col].values).mean().reindex(ordem)


def fig_familias(dados):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), sharex=True)
    for ax, (et, (te, S)) in zip(axs, dados.items()):
        te = te.assign(grupo_erro=te.localizacao + " · " + te.erro)
        ordem = [f"{l} · {e}" for l in ["Rural", "Urbana"] for e in ["VP", "FP", "FN", "VN"]]
        ordem = [o for o in ordem if (te.grupo_erro == o).sum() >= 10]
        c = contrib_familia(te, S, "grupo_erro", ordem)
        c.plot.barh(stacked=True, ax=ax, width=.7,
                    color=["#9e9ac8", "#08519c", "#74c476", "#fd8d3c", "#969696"][:c.shape[1]], legend=False)
        n = te.grupo_erro.value_counts()
        ax.set_yticks(range(len(ordem)), [f"{o} (n={n[o]})" for o in ordem], fontsize=7)
        ax.invert_yaxis()
        ax.axvline(0, color="black", lw=.7)
        ax.set_title(f"{et}: contribuição média por família", fontsize=10)
        ax.set_xlabel("SHAP médio (log-odds; > 0 empurra para alto risco)")
    axs[1].legend(fontsize=6.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIGURES / "04_familias_erro.png", dpi=150)
    return fig


def fig_proxy(t):
    fig, ax = plt.subplots(figsize=(11, 4))
    cores = dict(zip(SENS, ["#d7301f", "#238b45", "#6a51a3", "#2171b5", "#8c6d31"]))
    for g, s in t.groupby("grupo"):
        ax.scatter(s.auc_proxy, s["% do total"], color=cores[g], label=g, s=18, alpha=.8)
    top = t[(t.auc_proxy > .7) & (t["% do total"] > 3)].sort_values("auc_proxy", ascending=False).drop_duplicates("variavel")
    for _, r in top.head(8).iterrows():
        ax.annotate(ROTULO.get(r.variavel, r.variavel), (r.auc_proxy, r["% do total"]), fontsize=6.5,
                    xytext=(3, 2), textcoords="offset points")
    ax.axvline(.7, color="grey", ls="--", lw=.7)
    ax.set_xlabel("força de proxy: AUC da variável sozinha para identificar o grupo (0,5 = nenhuma)")
    ax.set_ylabel("importância no modelo (% do SHAP)")
    ax.set_title("EF-AF: variáveis importantes que também revelam o grupo sensível (quadrante superior direito)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "04_proxies.png", dpi=150)
    return fig


def fig_dependencia(te, S):
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.3))
    for ax, c in zip(axs, ["t_aband_af", "QT_MAT_FUND_AF", "pct_alfabetizados_15mais"]):
        if c not in S:
            continue
        for loc, cor in [("Urbana", "#2171b5"), ("Rural", "#d7301f")]:
            m = te.localizacao == loc
            ax.scatter(te.loc[m, c], S.loc[m, c], s=4, alpha=.35, color=cor, label=loc)
        ax.set_title(ROTULO[c], fontsize=9)
        ax.set_ylabel("SHAP" if c == "t_aband_af" else "")
        if c == "QT_MAT_FUND_AF":
            ax.set_xscale("symlog")
    axs[0].legend(fontsize=7, markerscale=3)
    fig.tight_layout()
    fig.savefig(FIGURES / "04_dependencia.png", dpi=150)
    return fig


# ------------------------------------------------------------------ relatório
def main():
    base = M.carregar()
    dados = {et: shap_etapa(base, et) for et in M.ETAPAS}
    imps = {et: importancia(S) for et, (te, S) in dados.items()}
    for et, imp in imps.items():
        imp.to_csv(TABLES / f"04_importancia_{et}.csv", index=False)
    te_af, S_af = dados["EF-AF"]
    prox, prox_total = proxies(te_af, imps["EF-AF"])
    prox.to_csv(TABLES / "04_proxies_EF-AF.csv", index=False)
    pd.DataFrame([{"grupo": g, "auc_todas_features": v[0], "n_grupo": v[1], "n_total": v[2]}
                  for g, v in prox_total.items()]).to_csv(TABLES / "04_proxies_conjunto.csv", index=False)
    abl = pd.concat([ablacao(base, et) for et in M.ETAPAS])
    abl.to_csv(TABLES / "04_ablacao.csv", index=False)
    fam = {et: (S.T.groupby(S.columns.map(FAMILIA)).sum().T.abs().mean() / S.abs().sum(1).mean() * 100)
           for et, (te, S) in dados.items()}
    pd.DataFrame(fam).rename_axis("família").to_csv(TABLES / "04_familias.csv")

    imp = imps["EF-AF"]
    hist = fam["EF-AF"]["Histórico de rendimento"]
    a = abl[abl.etapa == "EF-AF"].set_index("cenário")
    ref, so_hist = a.loc["Todas"], a.loc["−IBGE−infra−porte"]
    sem_hist = a.loc["−histórico"]
    cf = contrib_familia(te_af, S_af, "localizacao", ["Rural", "Urbana"])
    fn = contrib_familia(te_af.assign(ge=te_af.localizacao + " · " + te_af.erro), S_af, "ge", ["Urbana · FN"]).iloc[0]

    r = Relatorio(SAIDA, "Análise 4: Explicabilidade (SHAP) e variáveis proxy")
    r.secao("Objetivo e desenho")
    r.paragrafo("Entender POR QUE o modelo da Análise 3 erra de forma desigual: quais variáveis ele usa, como elas "
                "empurram escolas rurais e urbanas para o alto risco, e quais variáveis carregam a informação dos "
                "atributos sensíveis mesmo com esses atributos fora do modelo.")
    r.itens(["Modelo: XGBoost sem atributos sensíveis, treinado em 2016–18 e explicado no teste de 2019 (o mesmo da "
             "Análise 3). SHAP TreeExplainer exato; valores em log-odds. A variável e seu indicador de ausente são "
             "somados.",
             f"Amostra explicada: {milhar(len(te_af))} escolas EF-AF e {milhar(len(dados['EM'][0]))} escolas EM.",
             "Proxy: uma variável é proxy de um grupo quando, sozinha, separa o grupo do resto (AUC ≥ 0,7) E tem "
             "peso relevante no modelo. Também medimos quanto TODAS as features juntas revelam o grupo.",
             "Ablação: retreinar o modelo sem cada família de variáveis e medir desempenho e disparidade de erro (EOD)."])

    r.secao("Principais resultados")
    t1 = imp.iloc[0]
    r.itens([
        f"O histórico de rendimento da própria escola responde por {hist:.0f}% da contribuição do modelo no EF-AF "
        f"(variável nº 1: {t1['rótulo']}, {t1['% do total']:.0f}%). O modelo é, essencialmente, 'quem teve abandono alto "
        "continua tendo'.",
        f"Escolas rurais recebem em média {cf.loc['Rural'].sum():+.2f} log-odds e urbanas {cf.loc['Urbana'].sum():+.2f}. "
        f"A maior parte vem do histórico ({cf.loc['Rural', 'Histórico de rendimento']:+.2f} × "
        f"{cf.loc['Urbana', 'Histórico de rendimento']:+.2f}), mas porte e contexto municipal somam empurrões no "
        "mesmo sentido (Figura 2).",
        f"Escolas urbanas de alto risco não detectadas (FN): o histórico não sinalizava risco "
        f"({fn.loc['Histórico de rendimento']:+.2f}) e o porte grande puxa o escore para baixo "
        f"({fn.loc['Porte e matrícula']:+.2f}). São escolas cujo abandono SUBIU de um ano para o outro, algo que "
        "um modelo baseado em histórico não antecipa.",
        f"Ablação: tirar as famílias que funcionam como proxy não reduz a disparidade; o EOD rural × urbana até "
        f"aumenta ({ref['EOD Localização']:.2f} → {so_hist['EOD Localização']:.2f}).",
        "Proxies: as features juntas identificam escolas rurais com AUC "
        f"{prox_total['Rural'][0]:.2f}, municipais com {prox_total['Municipal'][0]:.2f} e terra indígena com "
        f"{prox_total['Terra indígena'][0]:.2f}. Tirar o atributo do modelo não esconde o grupo.",
        f"Ablação EF-AF: só com o histórico, a AUC vai de {ref.AUC:.3f} para {so_hist.AUC:.3f}. Sem o histórico, "
        f"a AUC cai para {sem_hist.AUC:.3f} e o EOD rural × urbana sobe para {sem_hist['EOD Localização']:.2f}. A disparidade não some ao tirar proxies, porque o próprio histórico "
        "de rendimento é desigual entre grupos (Análise 2)."])

    r.secao("1. Importância global")
    r.figura(fig_importancia(imps), "Figura 1. Média de |SHAP| por variável, teste 2019. Cor = família de variáveis.")
    tf = pd.DataFrame({et: v.round(1) for et, v in fam.items()}).sort_values("EF-AF", ascending=False)
    r.tabela(tf.reset_index().rename(columns={"index": "família"}).astype(str).replace(r"\.", ",", regex=True),
             "Tabela 1. Peso de cada família (% da soma de |SHAP|)", fonte=7)
    r.paragrafo("No EM, o histórico também domina. Variáveis de infraestrutura têm peso pequeno nas duas etapas: "
                "a infraestrutura importa como contexto (Análise 2), mas pouco acrescenta quando o histórico já está no modelo.")

    r.secao("2. Por que o erro é desigual: SHAP por grupo e tipo de erro")
    r.figura(fig_familias(dados), "Figura 2. Contribuição média de cada família ao escore, por localização × resultado "
             "(VP = alto risco detectado; FP = alarme falso; FN = alto risco não detectado; VN = baixo risco correto).")
    r.figura(fig_dependencia(te_af, S_af), "Figura 3. EF-AF: como o valor da variável vira contribuição (SHAP). "
             "Matrículas: escolas pequenas (quase todas rurais) recebem empurrão positivo independentemente do histórico.")
    r.itens(["Alarmes falsos rurais (FP): o histórico explica a maior parte, mas porte pequeno e município "
             "vulnerável somam o empurrão que passa a escola do corte.",
             "Urbanas não detectadas (FN): histórico neutro e porte grande puxando para baixo. O abandono dessas "
             "escolas subiu sem aviso no ano anterior.",
             "Leitura: o modelo usa o 'tipo de escola' como atalho. Isso aumenta acertos médios, mas concentra alarmes "
             "falsos nos grupos vulneráveis e falsos negativos nos favorecidos."])

    r.secao("3. Variáveis proxy de atributos sensíveis")
    r.figura(fig_proxy(prox), "Figura 4. Cada ponto é uma variável × grupo. Direita = revela o grupo; alto = pesa no modelo.")
    pt = pd.DataFrame([{"grupo": g, "escolas no grupo": n_pct(n, N), "AUC com todas as features": f2(a)}
                       for g, (a, n, N) in prox_total.items()])
    r.tabela(pt, "Tabela 2. Quanto o conjunto de features revela cada grupo (XGBoost, validação cruzada 5 dobras, EF-AF 2019)",
             fonte=7)
    top = (prox[prox.auc_proxy >= .7].sort_values(["grupo", "auc_proxy"], ascending=[True, False])
           .groupby("grupo").head(4))
    r.tabela(pd.DataFrame({"grupo": top.grupo, "variável": top.variavel.map(lambda c: ROTULO.get(c, c)),
                           "família": top.variavel.map(FAMILIA), "AUC proxy": top.auc_proxy.map(f2),
                           "% SHAP": top["% do total"].map(lambda x: f"{x:.1f}".replace(".", ","))}),
             "Tabela 3. Principais proxies por grupo (AUC ≥ 0,7)", fonte=7)
    r.paragrafo("Variáveis municipais (IBGE) são proxies naturais de terra indígena e de município vulnerável, e o "
                "porte (matrículas, turmas, docentes) é proxy de escola rural e municipal. Nenhuma delas é 'errada' "
                "em si: são informações legítimas de contexto. O risco está em o modelo usá-las como atalho no lugar "
                "do histórico da própria escola.")

    r.secao("4. Ablação: tirar proxies reduz a disparidade?")
    ab = abl.copy()
    for c in [c for c in ab if c.startswith(("EOD", "DPD"))]:
        ab[c] = ab[c].map(f2)
    ab["AUC"] = ab["AUC"].map(f3)
    r.tabela(ab.rename(columns={"EOD Contexto municipal (IBGE)": "EOD contexto mun.", "nº features": "nº feat."}),
             "Tabela 4. XGBoost retreinado sem cada família (−: família removida; teste 2019). EOD = maior diferença de TPR entre grupos",
             fonte=6.2)
    r.itens(["Tirar uma família por vez muda pouco a AUC e o EOD: as famílias se substituem (porte e IBGE carregam "
             "informação parecida sobre ruralidade).",
             "Tirar o histórico derruba a AUC e piora o EOD rural × urbana: sem ele, o modelo depende ainda mais do "
             "'tipo de escola'.",
             "Conclusão: a disparidade nasce principalmente da desigualdade REAL do desfecho e do histórico. Remover "
             "variáveis não é uma mitigação eficaz; as alternativas são ajustar a decisão (limiares por grupo, "
             "ThresholdOptimizer) ou usar o modelo apenas como triagem, com revisão humana. Isso entra na Análise 5."])

    r.secao("5. Limites")
    r.itens(["SHAP explica o MODELO, não a realidade: uma contribuição positiva do porte não significa que escolas "
             "pequenas causem abandono.",
             "Variáveis correlacionadas dividem o crédito entre si de forma instável; leia famílias, não variáveis isoladas.",
             "Análise feita com XGBoost; Random Forest e regressão logística têm desempenho e EOD parecidos (Análise 3), "
             "mas a distribuição de importâncias pode variar.",
             "A força de proxy é medida em 2019; com o código 8 de localização (2023+), os grupos mudam."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
