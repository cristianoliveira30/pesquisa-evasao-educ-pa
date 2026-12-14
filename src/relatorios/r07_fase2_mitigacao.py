"""Relatório 07 (Fase 2): comparação de estratégias de mitigação de viés.

Uso: python -m src.relatorios.r07_fase2_mitigacao
Pergunta: qual estratégia reduz a disparidade de erros entre escolas rurais e urbanas (e entre outros grupos)
com o menor custo em desempenho, e quais trocas cada uma impõe?

Protocolo (igual para todas):
  - Modelo base XGBoost, features sem atributos sensíveis (as mesmas da Análise 3).
  - Treino 2016–17; validação 2018 (para escolher limiares/pesos); teste 2019 e 2022 (robustez).
  - Atributo protegido: localização (rural × urbana). Efeito colateral medido em rede, contexto municipal, porte.
  - Orçamento: sempre que a estratégia permite, 25% das escolas sinalizadas por ano (mesmo do rótulo), para que a
    comparação não seja "ganhar fairness sinalizando mais".

Estratégias:
  E0  Base: top 25% dos escores (referência).
  E1  Pré-processamento: reponderação (Kamiran & Calders 2012): peso = P(grupo)P(y)/P(grupo, y).
  E2  Atributo explícito ("awareness"): localização entra como feature.
  E3  In-processamento: Exponentiated Gradient (Agarwal et al. 2018) com restrição de paridade de TPR.
      Decide pela própria regra (orçamento livre).
  E4  Pós-processamento, orçamento livre: ThresholdOptimizer, paridade de TPR (Hardt et al. 2016).
  E5  Pós-processamento, orçamento fixo: limiares por grupo que igualam o TPR na validação, com total de 25%.
  E6  Cota proporcional: top 25% DENTRO de cada grupo (paridade demográfica, orçamento fixo).
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from fairlearn.postprocessing import ThresholdOptimizer
from fairlearn.reductions import ExponentiatedGradient, TruePositiveRateParity
from sklearn.metrics import roc_auc_score

from src import modelagem as M
from src.config import FIGURES, ROOT, SEED, TABLES
from src.relatorios.pdf import Relatorio
from src.mitigacao import Float64, limiares_orcamento, xgb

SAIDA = ROOT / "reports" / "pdf" / "07_fase2_mitigacao.pdf"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
f2 = lambda x: "–" if pd.isna(x) else f"{x:.2f}".replace(".", ",")
f3 = lambda x: "–" if pd.isna(x) else f"{x:.3f}".replace(".", ",")
SENS = "localizacao"
TREINO, VALID, TESTES = [2016, 2017], [2018], [2019, 2022]
DIMS = ["Localização", "Rede", "Contexto municipal (IBGE)", "Porte"]
NOMES = {"E0": "E0 Base (top 25%)", "E1": "E1 Reponderação", "E2": "E2 Atributo explícito",
         "E3": "E3 Exp. Gradient (TPR)", "E4": "E4 Limiares livres", "E5": "E5 Limiares, orçamento 25%",
         "E6": "E6 Cota por grupo"}
CORES = dict(zip(NOMES, ["#252525", "#6baed6", "#9e9ac8", "#fd8d3c", "#e6550d", "#31a354", "#a1d99b"]))


def reponderar(d):
    """Kamiran & Calders: cada combinação grupo × rótulo pesa como se grupo e rótulo fossem independentes."""
    pg = d[SENS].value_counts(normalize=True)
    py = d.alvo.value_counts(normalize=True)
    pgy = d.groupby([SENS, "alvo"]).size() / len(d)
    return d.apply(lambda r: pg[r[SENS]] * py[r.alvo] / pgy[(r[SENS], r.alvo)], axis=1).values


def cota(score, anos, grupos, taxa=.25):
    s = pd.DataFrame({"s": score, "a": anos.values, "g": grupos.values})
    q = s.groupby(["a", "g"]).s.transform(lambda x: x.quantile(1 - taxa))
    return (s.s > q).astype(int).values


def sementes(base, etapa="EF-AF", seeds=(1, 2, 3, 4, 5)):
    """Robustez da reponderação (E1) à semente do XGBoost: EOD rural × urbana da base e de E1 por semente e ano."""
    d = M.rotular(base, etapa)
    tr = d[d.ano_desfecho.isin(TREINO)]
    w = reponderar(tr)
    linhas = []
    for seed in seeds:
        for nome, peso in [("E0", None), ("E1", w)]:
            est = xgb()
            est.set_params(random_state=seed)
            pipe = M.pipeline(est, False)
            pipe.fit(tr, tr.alvo) if peso is None else pipe.fit(tr, tr.alvo, mod__sample_weight=peso)
            for ano in TESTES:
                te = d[d.ano_desfecho == ano]
                p = M.decidir(pipe.predict_proba(te)[:, 1], te.ano_desfecho)
                y, g = te.alvo.values, te[SENS].values
                tpr = {k: p[(g == k) & (y == 1)].mean() for k in ["Rural", "Urbana"]}
                linhas.append(dict(semente=seed, estrategia=nome, ano=ano, eod=abs(tpr["Rural"] - tpr["Urbana"])))
    return pd.DataFrame(linhas)


def estrategias(base, etapa):
    d = M.rotular(base, etapa)
    tr, va = d[d.ano_desfecho.isin(TREINO)], d[d.ano_desfecho.isin(VALID)]
    te = d[d.ano_desfecho.isin(TESTES)]
    out = {}  # nome -> (score ou None, decisão)

    p0 = M.pipeline(xgb(), False).fit(tr, tr.alvo)
    s0 = p0.predict_proba(te)[:, 1]
    out["E0"] = (s0, M.decidir(s0, te.ano_desfecho))

    p1 = M.pipeline(xgb(), False).fit(tr, tr.alvo, mod__sample_weight=reponderar(tr))
    s1 = p1.predict_proba(te)[:, 1]
    out["E1"] = (s1, M.decidir(s1, te.ano_desfecho))

    tr2, te2 = tr.assign(rural=(tr[SENS] == "Rural").astype(float)), te.assign(rural=(te[SENS] == "Rural").astype(float))
    p2 = M.pipeline(xgb(), False, M.NUM + ["rural"]).fit(tr2, tr2.alvo)
    s2 = p2.predict_proba(te2)[:, 1]
    out["E2"] = (s2, M.decidir(s2, te.ano_desfecho))

    # E3: Exponentiated Gradient precisa de estimador que aceite sample_weight -> pré-processa fora
    prep = p0["prep"]
    Xtr, Xte = prep.transform(tr).astype("float64"), prep.transform(te).astype("float64")
    eg = ExponentiatedGradient(xgb(150), TruePositiveRateParity(), eps=0.02, max_iter=30)
    eg.fit(Xtr, tr.alvo.values, sensitive_features=tr[SENS].values)
    s3 = eg._pmf_predict(Xte)[:, 1]
    out["E3"] = (s3, np.asarray(eg.predict(Xte, random_state=SEED)).astype(int))

    to = ThresholdOptimizer(estimator=Float64(p0), constraints="true_positive_rate_parity",
                            objective="balanced_accuracy_score", prefit=True, predict_method="predict_proba")
    to.fit(va, va.alvo, sensitive_features=va[SENS])
    out["E4"] = (s0, np.asarray(to.predict(te, sensitive_features=te[SENS], random_state=SEED)).astype(int))

    sv = p0.predict_proba(va)[:, 1]
    th = limiares_orcamento(sv, va.alvo.values, va[SENS].values)
    out["E5"] = (s0, np.array([int(s >= th.get(g, np.inf)) for s, g in zip(s0, te[SENS])]))

    out["E6"] = (s0, cota(s0, te.ano_desfecho, te[SENS]))
    return te, out, th


def avaliar(te, out, etapa):
    linhas, grupos = [], []
    for ano in TESTES:
        m = (te.ano_desfecho == ano).values
        t, y = te[m], te.alvo.values[m]
        for k, (s, p) in out.items():
            p = p[m]
            fr, g = M.fairness(y, p, t)
            fr = fr.set_index("dimensao")
            loc = g[g.dimensao == "Localização"].set_index("grupo")
            linhas.append({"etapa": etapa, "ano": ano, "estratégia": k, "AUC": roc_auc_score(y, s[m]),
                           "sinalizadas": p.mean(), "recall": p[y == 1].mean(),
                           "precisão": y[p == 1].mean() if p.sum() else np.nan,
                           "TPR rural": loc.loc["Rural", "TPR"], "TPR urbana": loc.loc["Urbana", "TPR"],
                           "FPR rural": loc.loc["Rural", "FPR"], "FPR urbana": loc.loc["Urbana", "FPR"],
                           "EOD_lo loc": fr.loc["Localização", "EOD_lo"], "EOD_hi loc": fr.loc["Localização", "EOD_hi"],
                           "dif. FPR loc": fr.loc["Localização", "FPR_diff"],
                           "DPD loc": fr.loc["Localização", "DPD"],
                           **{f"EOD {k2}": fr.loc[k2, "EOD"] for k2 in DIMS}})
            grupos.append(g.assign(etapa=etapa, ano=ano, estrategia=k))
    return pd.DataFrame(linhas), pd.concat(grupos)


# ------------------------------------------------------------------ figuras
def fig_troca(t):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for ax, et in zip(axs, ["EF-AF", "EM"]):
        s = t[(t.etapa == et) & (t.ano == 2019)]
        for _, r in s.iterrows():
            ax.errorbar(r["EOD Localização"], r.recall, xerr=[[max(r["EOD Localização"] - r["EOD_lo loc"], 0)],
                        [max(r["EOD_hi loc"] - r["EOD Localização"], 0)]], fmt="o", color=CORES[r["estratégia"]],
                        ms=7 if r.sinalizadas > .27 else 5, mfc="white" if r.sinalizadas > .27 else CORES[r["estratégia"]],
                        capsize=2)
            ax.annotate(f"{r['estratégia']} ({r.sinalizadas:.0%})", (r["EOD Localização"], r.recall), fontsize=6.5,
                        xytext=(4, 3), textcoords="offset points")
        ax.axvline(.1, color="grey", ls=":", lw=.7)
        ax.set_xlabel("EOD rural × urbana (IC 95%)  ← mais justo")
        ax.set_ylabel("recall (alto risco detectado)")
        ax.set_title(f"{et}, 2019: troca entre justiça e detecção", fontsize=10)
    fig.text(.5, -.02, "Círculo cheio: orçamento ~25%. Círculo vazado: sinaliza mais de 27% das escolas. "
             "Entre parênteses: % sinalizadas.", ha="center", fontsize=7.5)
    fig.tight_layout()
    fig.savefig(FIGURES / "07_troca.png", dpi=150, bbox_inches="tight")
    return fig


def fig_tpr_fpr(t, etapa):
    s = t[(t.etapa == etapa) & (t.ano == 2019)].set_index("estratégia")
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.2), sharey=True)
    x = np.arange(len(s))
    for ax, (m, tit) in zip(axs, [("TPR", "Detecção (TPR)"), ("FPR", "Alarme falso (FPR)")]):
        ax.bar(x - .2, s[f"{m} rural"], .4, color="#d7301f", label="Rural")
        ax.bar(x + .2, s[f"{m} urbana"], .4, color="#2171b5", label="Urbana")
        ax.set_xticks(x, s.index, fontsize=8)
        ax.set_title(f"{etapa}, 2019: {tit}", fontsize=10)
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / f"07_tpr_fpr_{etapa}.png", dpi=150)
    return fig


def fig_colateral(t):
    s = t[(t.etapa == "EF-AF") & (t.ano == 2019)].set_index("estratégia")
    fig, ax = plt.subplots(figsize=(11, 3.3))
    x = np.arange(len(s))
    for i, (dim, cor) in enumerate(zip(DIMS, ["#d7301f", "#6a51a3", "#8c6d31", "#41ab5d"])):
        ax.bar(x + (i - 1.5) * .2, s[f"EOD {dim}"], .2, color=cor, label=dim)
    ax.set_xticks(x, s.index)
    ax.axhline(.1, color="grey", ls=":", lw=.7)
    ax.set_ylabel("EOD")
    ax.set_title("EF-AF, 2019: EOD em cada dimensão (a mitigação protege só localização)", fontsize=10)
    ax.legend(fontsize=7, ncol=4)
    fig.tight_layout()
    fig.savefig(FIGURES / "07_colateral.png", dpi=150)
    return fig


# ------------------------------------------------------------------ relatório
def tab(t, etapa, ano):
    s = t[(t.etapa == etapa) & (t.ano == ano)]
    return pd.DataFrame({"estratégia": s["estratégia"], "sinaliz.": s.sinalizadas.map(lambda x: f"{x:.0%}"),
                         "AUC": s.AUC.map(f3), "recall": s.recall.map(f2), "precisão": s["precisão"].map(f2),
                         "TPR rur/urb": [f"{f2(a)} / {f2(b)}" for a, b in zip(s["TPR rural"], s["TPR urbana"])],
                         "FPR rur/urb": [f"{f2(a)} / {f2(b)}" for a, b in zip(s["FPR rural"], s["FPR urbana"])],
                         "EOD loc [IC95]": [f"{f2(e)} [{f2(l)}; {f2(h)}]" for e, l, h in
                                            zip(s["EOD Localização"], s["EOD_lo loc"], s["EOD_hi loc"])],
                         "DPD loc": s["DPD loc"].map(f2)})


def main():
    base = M.carregar()
    res, grp, lims = [], [], {}
    for et in M.ETAPAS:
        te, out, th = estrategias(base, et)
        a, b = avaliar(te, out, et)
        res.append(a)
        grp.append(b)
        lims[et] = th
        print(et, "ok")
    t, g = pd.concat(res), pd.concat(grp)
    t.to_csv(TABLES / "07_estrategias.csv", index=False)
    sm = sementes(base)
    sm.to_csv(TABLES / "07_sementes.csv", index=False)
    faixa = lambda k, a: (lambda v: f"{f2(v.min())}–{f2(v.max())}")(sm[(sm.estrategia == k) & (sm.ano == a)].eod)
    g.to_csv(TABLES / "07_estrategias_grupos.csv", index=False)

    x = t[(t.etapa == "EF-AF") & (t.ano == 2019)].set_index("estratégia")
    x22 = t[(t.etapa == "EF-AF") & (t.ano == 2022)].set_index("estratégia")
    e = t[(t.etapa == "EM") & (t.ano == 2019)].set_index("estratégia")

    r = Relatorio(SAIDA, "Fase 2: Comparação de estratégias de mitigação de viés")
    r.secao("Pergunta e protocolo")
    r.paragrafo("As Análises 3–5 mostraram que o modelo detecta muito menos escolas urbanas de alto risco e gera mais "
                "alarmes falsos nas rurais, e que remover variáveis não resolve. Aqui comparamos sete estratégias, "
                "cobrindo as três famílias de mitigação (antes, durante e depois do treino), sob o mesmo protocolo.")
    r.itens(["Modelo base: XGBoost com as features da Análise 3 (sem atributos sensíveis). Treino 2016–17; "
             "validação 2018 (usada para escolher limiares); teste 2019; robustez 2022.",
             "Atributo protegido: localização (rural × urbana), a maior disparidade de erro encontrada. Efeitos "
             "colaterais medidos em rede, contexto municipal e porte.",
             "Orçamento: E0, E1, E2, E5 e E6 visam ~25% das escolas, como o rótulo. E3 e E4 decidem pela própria "
             "regra e podem sinalizar mais ou menos; a comparação justa é dentro do mesmo orçamento.",
             "Métricas: AUC, recall, precisão, TPR e FPR por grupo, EOD (IC 95% bootstrap), DPD."])
    r.tabela(pd.DataFrame({"estratégia": list(NOMES.values()), "família": [
        "referência", "pré-processamento", "pré (informação)", "in-processamento", "pós-processamento",
        "pós-processamento", "pós (cota)"], "usa o grupo na decisão?": ["não", "só no treino", "sim (feature)",
        "só no treino", "sim", "sim", "sim"], "orçamento": ["25%", "25%", "25%", "livre", "livre", "25%", "25%"]}),
        "Tabela 1. Estratégias comparadas", fonte=7)

    r.secao("Principais resultados")
    eod = lambda df, k: f2(df.loc[k, "EOD Localização"])
    r.itens([
        f"Com o mesmo orçamento (~25%), a reponderação (E1) é a que mais reduz a disparidade no EF-AF em 2019: EOD "
        f"rural × urbana de {eod(x, 'E0')} (base) para {eod(x, 'E1')}, com custo pequeno (recall "
        f"{f2(x.loc['E0', 'recall'])} → {f2(x.loc['E1', 'recall'])}; precisão {f2(x.loc['E0', 'precisão'])} → "
        f"{f2(x.loc['E1', 'precisão'])}). Ela também reduz o EOD por rede ({f2(x.loc['E0', 'EOD Rede'])} → "
        f"{f2(x.loc['E1', 'EOD Rede'])}). Vantagem: usa o grupo só no TREINO, não na decisão.",
        f"Em 2022 a reponderação perde parte do efeito: EOD {eod(x22, 'E1')} (base {eod(x22, 'E0')}). Repetido com "
        f"{sm.semente.nunique()} sementes do XGBoost, o padrão se mantém: EOD de E1 {faixa('E1', 2019)} em 2019 e "
        f"{faixa('E1', 2022)} em 2022, contra {faixa('E0', 2019)} e {faixa('E0', 2022)} da base "
        "(reports/tables/07_sementes.csv).",
        f"Limiares por grupo com orçamento (E5) chegam a EOD {eod(x, 'E5')} em 2019 e {eod(x22, 'E5')} em 2022, mas "
        f"os limiares fixados em 2018 não preservam o orçamento: sinalizam {x.loc['E5', 'sinalizadas']:.0%} em 2019 e "
        f"só {x22.loc['E5', 'sinalizadas']:.0%} em 2022 (recall {f2(x22.loc['E5', 'recall'])}). Precisariam ser "
        "recalculados a cada ano.",
        f"Limiares livres (E4) igualam a detecção (EOD {eod(x, 'E4')}) sinalizando {x.loc['E4', 'sinalizadas']:.0%} "
        f"das escolas: maior recall ({f2(x.loc['E4', 'recall'])}), menor precisão ({f2(x.loc['E4', 'precisão'])}).",
        f"Atributo explícito (E2) não muda nada (EOD {eod(x, 'E2')}): o modelo já reconstruía a localização por proxies.",
        f"Exponentiated Gradient (E3) reduz o EOD para {eod(x, 'E3')}, mas à custa de detectar menos em todos os "
        f"grupos (recall {f2(x.loc['E3', 'recall'])}, só {x.loc['E3', 'sinalizadas']:.0%} sinalizadas) e de uma "
        "decisão aleatorizada, difícil de explicar.",
        f"Cota por grupo (E6) iguala a taxa de sinalização (DPD {f2(x.loc['E6', 'DPD loc'])}) e INVERTE a "
        f"disparidade: TPR urbana {f2(x.loc['E6', 'TPR urbana'])} × rural {f2(x.loc['E6', 'TPR rural'])} (EOD "
        f"{eod(x, 'E6')}). Paridade demográfica e igualdade de oportunidade são objetivos diferentes.",
        f"No EM, a disparidade da base já é pequena (EOD {eod(e, 'E0')}, IC largo); nenhuma estratégia se distingue "
        "com segurança."])

    r.secao("1. Troca entre justiça e detecção")
    r.figura(fig_troca(t), "Figura 1. Cada ponto é uma estratégia: EOD (eixo x, menor = mais justo) × recall (eixo y).")
    r.figura(fig_tpr_fpr(t, "EF-AF"), "Figura 2. EF-AF, 2019: TPR e FPR de escolas rurais e urbanas por estratégia.")

    r.secao("2. Resultados detalhados")
    r.tabela(tab(t, "EF-AF", 2019), "Tabela 2a. EF-AF, teste 2019", fonte=6)
    r.tabela(tab(t, "EF-AF", 2022), "Tabela 2b. EF-AF, 2022 (robustez)", fonte=6)
    r.tabela(tab(t, "EM", 2019), "Tabela 2c. EM, teste 2019", fonte=6)
    r.paragrafo("E4, E5 e E6 reutilizam os escores da base: a AUC é a mesma porque só a regra de decisão muda. "
                "Tabela completa (com EM 2022): reports/tables/07_estrategias.csv.")

    r.secao("3. Efeitos colaterais em outras dimensões")
    r.figura(fig_colateral(t), "Figura 3. EF-AF, 2019: EOD por dimensão para cada estratégia.")
    r.paragrafo("Como rural, municipal, pequena e município vulnerável se sobrepõem, proteger a localização tende a "
                "reduzir também as disparidades das outras dimensões, mas não de forma garantida. Uma estratégia "
                "por um único atributo não é uma auditoria completa: as métricas das demais dimensões devem continuar "
                "sendo publicadas.")

    r.secao("4. Leitura e recomendação")
    r.itens(["Não há estratégia vencedora em todos os critérios. A escolha depende do uso (apoio ou sanção), do "
             "orçamento e de se é aceitável usar o grupo na decisão.",
             "Para triagem com orçamento fixo, a recomendação é a reponderação (E1): maior redução da disparidade em "
             "2019, custo pequeno e sem usar a localização na decisão. Condição: monitorar o EOD a cada ano e "
             "re-treinar, porque o efeito não se manteve em 2022.",
             "Alternativa: limiares por grupo (E5) recalculados a cada ano para manter o orçamento. Isso exige usar a "
             "localização na decisão; para escolas o dado é público e o critério é territorial, defensável em "
             "política de equidade, mas a regra deve ser publicada.",
             "Se o orçamento puder crescer, limiares livres (E4) maximizam a detecção com disparidade baixa.",
             "Evitar cotas por grupo (E6) quando o objetivo é igualar erros: elas trocam um viés por outro.",
             "Nenhuma estratégia resolve os falsos negativos de escolas cujo abandono sobe sem aviso: para isso é "
             "preciso informação nova (ex.: frequência mensal), não ajuste de modelo."])

    r.secao("5. Limites")
    r.itens(["Um só atributo protegido por vez; mitigação interseccional (ex.: rural × indígena) não foi testada "
             "por falta de tamanho nos grupos.",
             "E3 usa uma versão menor do XGBoost (150 árvores) por custo computacional; seu escore é uma mistura de "
             "decisões binárias, por isso a AUC é baixa e a decisão é aleatorizada.",
             "Limiares escolhidos em 2018 podem não servir em anos com mudança de regra (regime novo).",
             "Avaliação em escola-ano: não mede efeitos sobre estudantes."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
