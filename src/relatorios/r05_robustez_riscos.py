"""Relatório 05: Análise 5, robustez temporal, teste de mitigação e matriz de riscos (IA Responsável).

Uso: python -m src.modelagem && python -m src.relatorios.r05_robustez_riscos
Partes:
  1. Robustez temporal: janela expansível (treina em todos os anos normais anteriores, testa no ano seguinte),
     2017–2024. AUC e EOD por ano. Deriva (PSI) das variáveis principais em relação a 2016–18.
  2. Mitigação: pós-processamento com limiares por grupo (fairlearn ThresholdOptimizer, paridade de TPR por
     localização). Limiares ajustados em 2018 (validação), avaliados em 2019 e 2022.
  3. Matriz de riscos: probabilidade × impacto, com a evidência de cada análise e a mitigação proposta.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from fairlearn.postprocessing import ThresholdOptimizer
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.metrics import roc_auc_score

from src import modelagem as M
from src.config import FIGURES, ROOT, SEED, TABLES
from src.relatorios.formato import milhar, n_pct
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "05_robustez_riscos.pdf"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
f2 = lambda x: "–" if pd.isna(x) else f"{x:.2f}".replace(".", ",")
f3 = lambda x: "–" if pd.isna(x) else f"{x:.3f}".replace(".", ",")
NORMAIS = [2016, 2017, 2018, 2019, 2022]
TESTES = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024]
DIMS = ["Localização", "Rede", "Contexto municipal (IBGE)", "Porte"]
PSI_VARS = ["t_tdi_af", "t_aband_af", "t_reprov_af", "t_aband_em", "t_tdi_em", "QT_MAT_FUND_AF", "QT_MAT_MED"]


def periodo(a):
    return "pandemia" if a in (2020, 2021) else "regime novo" if a >= 2023 else "normal"


# ------------------------------------------------------------------ 1. robustez temporal
def janela(base, etapa):
    """Treina com todos os anos NORMAIS anteriores ao teste (sem pandemia), testa no ano."""
    d = M.rotular(base, etapa)
    linhas = []
    for ano in TESTES:
        tr = d[d.ano_desfecho.isin([a for a in NORMAIS if a < ano])]
        te = d[d.ano_desfecho == ano]
        pipe = M.pipeline(M.modelos()["XGBoost"], False).fit(tr, tr.alvo)
        s = pipe.predict_proba(te)[:, 1]
        p = M.decidir(s, te.ano_desfecho)
        fr = M.fairness(te.alvo.values, p, te)[0].set_index("dimensao")
        linhas.append({"etapa": etapa, "ano teste": ano, "período": periodo(ano),
                       "anos treino": f"{tr.ano_desfecho.min()}–{tr.ano_desfecho.max()}", "n": len(te),
                       "AUC": roc_auc_score(te.alvo, s), "recall": p[te.alvo.values == 1].mean(),
                       **{f"EOD {k}": fr.loc[k, "EOD"] for k in DIMS}})
    return pd.DataFrame(linhas)


def psi(ref, atual, bins=10):
    """Population Stability Index: < 0,10 estável; 0,10–0,25 moderado; > 0,25 deriva forte."""
    ref, atual = ref.dropna(), atual.dropna()
    if ref.nunique() < 3 or len(atual) < 30:
        return np.nan
    cortes = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    cortes[0], cortes[-1] = -np.inf, np.inf
    r = np.histogram(ref, cortes)[0] / len(ref) + 1e-4
    a = np.histogram(atual, cortes)[0] / len(atual) + 1e-4
    return float(((a - r) * np.log(a / r)).sum())


def deriva(base):
    d = base[base.ano_desfecho.notna()]
    ref = d[d.ano_desfecho.isin([2016, 2017, 2018])]
    linhas = []
    for ano in TESTES:
        at = d[d.ano_desfecho == ano]
        rede = at.dependencia == "Estadual"
        for v in PSI_VARS:
            linhas.append({"ano": ano, "variável": v, "PSI todas": psi(ref[v], at[v]),
                           "PSI estadual": psi(ref.loc[ref.dependencia == "Estadual", v], at.loc[rede, v])})
    return pd.DataFrame(linhas)


# ------------------------------------------------------------------ 2. mitigação
class Float64(ClassifierMixin, BaseEstimator):
    """fairlearn 0.15 + pandas 3 falham com escores float32 do XGBoost; devolve float64."""
    def __init__(self, pipe=None):
        self.pipe = pipe
        self.classes_ = np.array([0, 1])

    def fit(self, *a, **k):
        return self

    def predict_proba(self, X):
        return self.pipe.predict_proba(X).astype("float64")


def mitigacao(base, etapa, sens="localizacao"):
    d = M.rotular(base, etapa)
    tr, va = d[d.ano_desfecho.isin([2016, 2017])], d[d.ano_desfecho == 2018]
    pipe = M.pipeline(M.modelos()["XGBoost"], False).fit(tr, tr.alvo)
    to = ThresholdOptimizer(estimator=Float64(pipe), constraints="true_positive_rate_parity",
                            objective="balanced_accuracy_score", prefit=True, predict_method="predict_proba")
    to.fit(va, va.alvo, sensitive_features=va[sens])
    linhas, grupos = [], []
    for ano in [2019, 2022]:
        te = d[d.ano_desfecho == ano]
        s = pipe.predict_proba(te)[:, 1]
        for nome, p in [("Original (top 25%)", M.decidir(s, te.ano_desfecho)),
                        ("Limiares por grupo", to.predict(te, sensitive_features=te[sens], random_state=SEED))]:
            p = np.asarray(p).astype(int)
            fr, g = M.fairness(te.alvo.values, p, te)
            fr = fr.set_index("dimensao")
            y = te.alvo.values
            linhas.append({"etapa": etapa, "ano": ano, "decisão": nome,
                           "sinalizadas": n_pct(p.sum(), len(p)), "recall": p[y == 1].mean(),
                           "precisão": y[p == 1].mean() if p.sum() else np.nan,
                           **{f"EOD {k}": fr.loc[k, "EOD"] for k in DIMS},
                           "dif. FPR localização": fr.loc["Localização", "FPR_diff"]})
            grupos.append(g[g.dimensao == "Localização"].assign(etapa=etapa, ano=ano, decisao=nome))
    return pd.DataFrame(linhas), pd.concat(grupos)


# ------------------------------------------------------------------ 3. matriz de riscos
RISCOS = [  # (id, risco, probabilidade 1–5, impacto 1–5, evidência, mitigação)
    ("R1", "Falsos negativos em escolas urbanas/grandes (abandono que sobe sem aviso)", 4, 4,
     "TPR urbana 0,29 × rural 0,64 (A3); FN urbanas com histórico neutro (A4)",
     "Limiares por grupo; alerta adicional para variação brusca; não usar o modelo como único critério"),
    ("R2", "Alarmes falsos concentrados em escolas rurais, pequenas e de municípios vulneráveis", 4, 3,
     "FPR rural 21% × urbana 2% (A3); porte e IBGE como atalho (A4)",
     "Tratar sinalização como triagem; visita/diagnóstico antes de qualquer ação; nunca usar para punição"),
    ("R3", "Mudança de regra de registro invalida o modelo (regime novo, progressão continuada)", 5, 5,
     "AUC do EM cai para ~0,60 em 2023–24 (A3); persistência ~0 na rede estadual (A1b)",
     "Monitorar AUC/PSI por rede a cada ano; retreinar ou suspender por rede; documentar mudanças normativas"),
    ("R4", "Choques externos (pandemia) distorcem rótulo e features", 3, 4,
     "Aprovação ~99% em 2020; corte top 25% EM em 2020 = 0,6% (A1b, A3)",
     "Excluir períodos atípicos do treino (V1); rótulo relativo por ano; flag de período"),
    ("R5", "Proxies reconstroem atributos sensíveis (fairness por omissão não funciona)", 5, 3,
     "Features identificam rural/municipal/indígena com AUC 0,98 (A4)",
     "Auditar por grupo em vez de esconder atributos; publicar métricas por grupo"),
    ("R6", "Grupos pequenos sem avaliação confiável (quilombola, terra indígena, comunidade tradicional)", 4, 4,
     "Quilombola n=91 em 2019; IC do EOD largos; EM sem grupos diferenciados avaliáveis (A3)",
     "Agregar anos para auditoria; consulta às comunidades; não automatizar decisões nesses grupos"),
    ("R7", "Dados ausentes ou viesados (raça não declarada ~40%, INSE/IDEB só em escolas avaliadas)", 5, 3,
     "INSE cobre ~25% das municipais rurais; IDEB ausente onde o abandono é maior (A1)",
     "Não usar INSE/IDEB como feature; estimar raça só para descrição, com incerteza explícita"),
    ("R8", "Taxas instáveis em escolas pequenas geram rótulo ruidoso", 4, 2,
     "47% das escolas < 20 matrículas com abandono 0 e 16% com ≥ 25% (A1)",
     "Estratificar resultados por porte; considerar mínimo de matrículas ou agregação plurianual"),
    ("R9", "Uso indevido: ranking vira critério de financiamento, bônus ou punição", 2, 5,
     "Lei 10.181/2023 vincula bônus a metas de aprovação (contexto A1)",
     "Governança: finalidade restrita a apoio; documentação (model card); revisão humana obrigatória"),
    ("R10", "Unidade escola-ano não enxerga desigualdade dentro da escola (alunos)", 5, 2,
     "Resultados descrevem escolas, não estudantes (A2)",
     "Declarar limite; usar como triagem territorial, não como diagnóstico individual"),
]


def matriz():
    t = pd.DataFrame(RISCOS, columns=["id", "risco", "prob", "impacto", "evidência", "mitigação"])
    t["nível"] = t.prob * t.impacto
    t["classe"] = pd.cut(t["nível"], [0, 6, 12, 25], labels=["baixo", "médio", "alto"]).astype(str)
    return t.sort_values("nível", ascending=False)


# ------------------------------------------------------------------ figuras
def fig_janela(j):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.7))
    for et, cor in [("EF-AF", "#08519c"), ("EM", "#d7301f")]:
        s = j[j.etapa == et]
        axs[0].plot(s["ano teste"], s.AUC, marker="o", color=cor, label=et)
        axs[1].plot(s["ano teste"], s["EOD Localização"], marker="o", color=cor, label=f"{et}: localização")
        axs[1].plot(s["ano teste"], s["EOD Contexto municipal (IBGE)"], marker="s", ls="--", color=cor, alpha=.6,
                    label=f"{et}: contexto mun.")
    for ax in axs:
        ax.axvspan(2019.5, 2021.5, color="orange", alpha=.12)
        ax.axvspan(2022.5, 2024.5, color="red", alpha=.06)
        ax.set_xticks(TESTES)
        ax.legend(fontsize=7)
    axs[0].set_title("AUC no ano de teste (janela expansível)", fontsize=10)
    axs[0].axhline(.5, color="grey", lw=.6)
    axs[1].set_title("EOD (maior diferença de TPR entre grupos)", fontsize=10)
    axs[1].axhline(.1, color="grey", ls=":", lw=.7)
    fig.tight_layout()
    fig.savefig(FIGURES / "05_janela_temporal.png", dpi=150)
    return fig


def fig_psi(dv):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.4), sharey=True)
    for ax, col, tit in zip(axs, ["PSI todas", "PSI estadual"], ["todas as redes", "rede estadual"]):
        p = dv.pivot(index="variável", columns="ano", values=col)
        im = ax.imshow(p.values, cmap="Reds", vmin=0, vmax=.5, aspect="auto")
        ax.set_xticks(range(p.shape[1]), p.columns, fontsize=7)
        ax.set_yticks(range(p.shape[0]), p.index, fontsize=7)
        for i in range(p.shape[0]):
            for k in range(p.shape[1]):
                v = p.values[i, k]
                if not np.isnan(v):
                    ax.text(k, i, f"{v:.2f}", ha="center", va="center", fontsize=6,
                            color="white" if v > .3 else "black")
        ax.set_title(f"PSI vs 2016–18, {tit}", fontsize=10)
        ax.set_xlabel("ano do desfecho (variáveis do ano anterior)", fontsize=7)
    fig.colorbar(im, ax=axs, shrink=.8, label="PSI")
    fig.savefig(FIGURES / "05_psi.png", dpi=150, bbox_inches="tight")
    return fig


def fig_mitig(g):
    s = g[(g.ano == 2019)]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.2), sharey=True)
    for ax, et in zip(axs, ["EF-AF", "EM"]):
        x = s[s.etapa == et]
        lab = [f"{dec.split(' ')[0]}\n{gr}" for dec, gr in zip(x.decisao, x.grupo)]
        pos = np.arange(len(x))
        ax.bar(pos - .2, x.TPR, .4, label="TPR", color="#2c7fb8")
        ax.bar(pos + .2, x.FPR, .4, label="FPR", color="#fdae61")
        ax.set_xticks(pos, lab, fontsize=7)
        ax.set_title(f"{et}, 2019: original × limiares por grupo (localização)", fontsize=9.5)
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "05_mitigacao.png", dpi=150)
    return fig


def fig_matriz(t):
    fig, ax = plt.subplots(figsize=(7, 4.6))
    z = np.add.outer(np.arange(1, 6), np.arange(1, 6))
    ax.imshow(np.outer(np.arange(1, 6), np.arange(1, 6)), cmap="RdYlGn_r", origin="lower", alpha=.55,
              extent=(.5, 5.5, .5, 5.5), vmin=1, vmax=25)
    for (p, i), s in t.groupby(["prob", "impacto"]):
        ax.text(i, p, "\n".join(s.id), ha="center", va="center", fontsize=8, fontweight="bold")
    ax.set_xlabel("impacto")
    ax.set_ylabel("probabilidade")
    ax.set_xticks(range(1, 6))
    ax.set_yticks(range(1, 6))
    ax.set_title("Matriz de riscos (probabilidade × impacto)")
    fig.tight_layout()
    fig.savefig(FIGURES / "05_matriz_riscos.png", dpi=150)
    return fig


# ------------------------------------------------------------------ relatório
def fmt(df, cols3=(), cols2=()):
    df = df.copy()
    for c in cols3:
        df[c] = df[c].map(f3)
    for c in cols2:
        df[c] = df[c].map(f2)
    return df


def main():
    base = M.carregar()
    j = pd.concat([janela(base, e) for e in M.ETAPAS])
    j.to_csv(TABLES / "05_janela_temporal.csv", index=False)
    base_y = pd.concat([M.rotular(base, e).assign(etapa=e) for e in M.ETAPAS]).drop_duplicates(["escola", "ano"])
    dv = deriva(base_y)
    dv.to_csv(TABLES / "05_psi.csv", index=False)
    mt, mg = zip(*[mitigacao(base, e) for e in M.ETAPAS])
    mt, mg = pd.concat(mt), pd.concat(mg)
    mt.to_csv(TABLES / "05_mitigacao.csv", index=False)
    mg.to_csv(TABLES / "05_mitigacao_grupos.csv", index=False)
    rm = matriz()
    rm.to_csv(TABLES / "05_matriz_riscos.csv", index=False)

    jj = j.set_index(["etapa", "ano teste"])
    m19 = mt[(mt.ano == 2019) & (mt.etapa == "EF-AF")].set_index("decisão")
    m22 = mt[(mt.ano == 2022) & (mt.etapa == "EF-AF")].set_index("decisão")
    e19 = mt[(mt.ano == 2019) & (mt.etapa == "EM")].set_index("decisão")
    o, l = "Original (top 25%)", "Limiares por grupo"
    psi_e = dv[(dv["variável"] == "t_aband_em") & (dv.ano == 2024)]["PSI estadual"].iloc[0]

    r = Relatorio(SAIDA, "Análise 5: Robustez temporal, mitigação e matriz de riscos")
    r.secao("Objetivo e desenho")
    r.paragrafo("Verificar se o modelo continua válido e justo quando o contexto muda (pandemia, regime novo), testar "
                "uma mitigação da disparidade de erros encontrada nas Análises 3 e 4 e consolidar os riscos de uso "
                "em uma matriz de IA Responsável.")
    r.itens(["Janela expansível: para cada ano de teste (2017–2024), o XGBoost é treinado com TODOS os anos normais "
             "anteriores (2016, 2017, 2018, 2019, 2022), nunca com anos de pandemia. Assim se vê o que aconteceria "
             "com um modelo em uso real a cada ano.",
             "Deriva: PSI (Population Stability Index) das variáveis principais em relação a 2016–18. "
             "Referência: < 0,10 estável; 0,10–0,25 moderada; > 0,25 forte.",
             "Mitigação: limiares de decisão diferentes por localização (fairlearn ThresholdOptimizer, paridade de "
             "TPR, objetivo acurácia balanceada). Treino 2016–17, limiares ajustados em 2018, avaliação em 2019 e 2022.",
             "Matriz de riscos: probabilidade e impacto de 1 a 5, nível = produto; cada risco com evidência das "
             "análises anteriores (A1–A4) e mitigação proposta."])

    r.secao("Principais resultados")
    r.itens([
        f"Em anos normais o modelo é estável: AUC EF-AF {j[(j.etapa == 'EF-AF') & (j['período'] == 'normal')].AUC.min():.2f}–"
        f"{j[(j.etapa == 'EF-AF') & (j['período'] == 'normal')].AUC.max():.2f}.",
        f"Na pandemia o desempenho cai (EF-AF 2020: AUC {jj.loc[('EF-AF', 2020), 'AUC']:.2f}; "
        f"EM 2020: {jj.loc[('EM', 2020), 'AUC']:.2f}), porque o rótulo quase some (aprovação automática).",
        f"No regime novo, o EM quebra: AUC {jj.loc[('EM', 2023), 'AUC']:.2f} (2023) e {jj.loc[('EM', 2024), 'AUC']:.2f} "
        f"(2024). O PSI do abandono EM na rede estadual em 2024 é {psi_e:.2f} (deriva forte). O EF-AF, majoritariamente "
        "municipal, resiste melhor.",
        f"A disparidade de erro piora fora dos anos normais: EOD rural × urbana EF-AF de "
        f"{jj.loc[('EF-AF', 2019), 'EOD Localização']:.2f} (2019) para {jj.loc[('EF-AF', 2023), 'EOD Localização']:.2f} (2023).",
        f"Limiares por grupo reduzem o EOD rural × urbana no EF-AF de {m19.loc[o, 'EOD Localização']:.2f} para "
        f"{m19.loc[l, 'EOD Localização']:.2f} em 2019 (2022: {m22.loc[o, 'EOD Localização']:.2f} → "
        f"{m22.loc[l, 'EOD Localização']:.2f}). O custo: mais escolas sinalizadas ({m19.loc[o, 'sinalizadas']} → "
        f"{m19.loc[l, 'sinalizadas']}) e precisão de {m19.loc[o, 'precisão']:.2f} para {m19.loc[l, 'precisão']:.2f}. "
        f"No EM a mitigação não ajuda (EOD {e19.loc[o, 'EOD Localização']:.2f} → {e19.loc[l, 'EOD Localização']:.2f} em "
        "2019): a disparidade rural × urbana ali já era pequena.",
        f"Matriz de riscos: {(rm.classe == 'alto').sum()} riscos altos. O maior é a mudança de regra de registro (R3), "
        "seguido de falsos negativos urbanos (R1), proxies (R5) e dados ausentes/viesados (R7)."])

    r.secao("1. Robustez temporal (janela expansível)")
    r.figura(fig_janela(j), "Figura 1. AUC e EOD por ano de teste. Faixas: pandemia (laranja) e regime novo (vermelho).")
    jt = j[["etapa", "ano teste", "período", "anos treino", "n", "AUC", "recall"] + [f"EOD {k}" for k in DIMS]].copy()
    jt["ano teste"] = jt["ano teste"].astype(str)
    jt["n"] = jt["n"].map(milhar)
    r.tabela(fmt(jt, ["AUC"], ["recall"] + [f"EOD {k}" for k in DIMS]).rename(
        columns={"EOD Contexto municipal (IBGE)": "EOD contexto mun.", "EOD Localização": "EOD local."}),
        "Tabela 1. Desempenho e fairness por ano de teste (XGBoost, top 25%)", fonte=6.2)

    r.secao("2. Deriva das variáveis (PSI)")
    r.figura(fig_psi(dv), "Figura 2. PSI de cada variável em relação a 2016–18, todas as redes e só rede estadual.")
    r.paragrafo("As variáveis de histórico (abandono, reprovação) mudam de distribuição na pandemia e, na rede "
                "estadual, de novo a partir de 2023/2024 (features de 2023 refletem o regime novo). Matrículas são "
                "estáveis. Um sistema em uso deveria calcular esse PSI todo ano, por rede, e suspender a predição "
                "onde a deriva for forte.")

    r.secao("3. Mitigação: limiares por grupo")
    r.figura(fig_mitig(mg), "Figura 3. TPR e FPR por localização, antes e depois dos limiares por grupo (2019).")
    mtt = mt.copy()
    mtt["ano"] = mtt.ano.astype(str)
    mtt["decisão"] = mtt["decisão"].map({"Original (top 25%)": "top 25%", "Limiares por grupo": "por grupo"})
    r.tabela(fmt(mtt, (), ["recall", "precisão", "dif. FPR localização"] + [f"EOD {k}" for k in DIMS]).rename(
        columns={"EOD Contexto municipal (IBGE)": "EOD contexto mun.", "dif. FPR localização": "dif. FPR local.",
                 "EOD Localização": "EOD local."}),
        "Tabela 2. Original × limiares por grupo (sinalizadas: n e % das escolas)", fonte=6.2)
    r.itens(["Os limiares usam só a localização, mas o EOD de rede, porte e contexto municipal também cai, porque "
             "esses grupos se sobrepõem (rural ≈ municipal ≈ pequena). Parte da melhora, porém, vem de sinalizar "
             "mais escolas: a comparação não é com o mesmo orçamento de 25%.",
             "No EM, onde a disparidade por localização já era pequena, os limiares por grupo pioram o EOD e a "
             "diferença de FPR. A mitigação deve ser escolhida por etapa, não aplicada de forma automática.",
             "Exige saber o grupo da escola na hora da decisão. Para escolas isso é público (Censo Escolar), mas o "
             "uso explícito do atributo deve ser justificado e documentado.",
             "A troca é real: igualar a detecção sinaliza mais escolas. Se a ação for apoio (não punição), o custo de "
             "um alarme falso é baixo e a troca tende a valer a pena."])

    r.secao("4. Matriz de riscos (IA Responsável)")
    r.figura(fig_matriz(rm), "Figura 4. Riscos posicionados por probabilidade e impacto. Cor: nível (verde baixo, vermelho alto).")
    r.paragrafo("Riscos ordenados por nível (probabilidade × impacto). Tabela completa: reports/tables/05_matriz_riscos.csv.")
    for _, x in rm.iterrows():
        r.paragrafo(f"{x.id}. {x.risco}. Nível {x['nível']} ({x.classe}: probabilidade {x.prob}, impacto {x.impacto}). "
                    f"Evidência: {x['evidência']}. Mitigação: {x['mitigação']}.")

    r.secao("5. Recomendações de uso")
    r.itens(["Usar o modelo apenas como triagem para priorizar APOIO (busca ativa, acompanhamento), nunca para "
             "punição, ranking público ou financiamento.",
             "Publicar métricas por grupo (TPR, FPR, EOD) a cada ciclo, junto com AUC e PSI por rede.",
             "Suspender ou retreinar por rede quando houver mudança normativa (ex.: rede estadual a partir de 2023).",
             "Complementar com um sinal de variação brusca (abandono subindo) para reduzir falsos negativos urbanos.",
             "Revisão humana obrigatória e escuta das comunidades indígenas, quilombolas e tradicionais, onde os "
             "dados são poucos demais para auditoria estatística confiável."])

    r.secao("6. Limites")
    r.itens(["A mitigação foi testada só com localização e um tipo de restrição; outras (equalized odds, por rede) "
             "podem dar trocas diferentes.",
             "Probabilidade e impacto da matriz são julgamentos fundamentados nas evidências, não medidas.",
             "A janela expansível usa um só modelo (XGBoost); Análise 3 mostra que os outros se comportam de forma parecida."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
