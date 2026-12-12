"""Relatório 03: Análise 3, modelagem preditiva e métricas de fairness.

Uso: python -m src.modelagem && python -m src.relatorios.r03_modelagem_fairness
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FIGURES, ROOT, ROTULO_PRIVADA, TABLES
from src.relatorios.formato import milhar, n_pct
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "03_modelagem_fairness.pdf"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
CEN = ["Teste 2019", "2022 (features pandemia)", "2023–24 (regime novo)"]
REF = "RandomForest"  # modelo de referência para as figuras de fairness

perf = pd.read_csv(TABLES / "03_desempenho.csv")
fair = pd.read_csv(TABLES / "03_fairness.csv")
grp = pd.read_csv(TABLES / "03_fairness_por_grupo.csv")
cortes = pd.read_csv(TABLES / "03_cortes_alvo.csv")
f3 = lambda x: "–" if pd.isna(x) else f"{x:.3f}".replace(".", ",")
f2 = lambda x: "–" if pd.isna(x) else f"{x:.2f}".replace(".", ",")


def fig_desempenho():
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
    d = perf[(perf.recorte == "Geral") & (perf.variante == "sem_sensiveis") & (perf.alvo == "alvo")]
    for ax, et in zip(axs, ["EF-AF", "EM"]):
        s = d[d.etapa == et].pivot(index="cenario", columns="modelo", values="auc").reindex(CEN)
        s.plot.bar(ax=ax, rot=0, width=.75, color=["#9ecae1", "#3182bd", "#08519c"])
        ax.set_title(f"{et}: AUC por cenário", fontsize=10)
        ax.set_ylim(.5, .95)
        ax.set_xlabel("")
        ax.axhline(.5, color="grey", lw=.6)
        ax.legend(fontsize=7, loc="lower left")
        ax.tick_params(axis="x", labelsize=7)
    axs[0].set_ylabel("AUC (0,5 = acaso)")
    fig.tight_layout()
    fig.savefig(FIGURES / "03_auc.png", dpi=150)
    return fig


def fig_tpr_fpr(etapa):
    d = grp[(grp.etapa == etapa) & (grp.cenario == "Teste 2019") & (grp.modelo == REF) &
            (grp.variante == "sem_sensiveis") & (grp.alvo == "alvo")]
    dims = list(dict.fromkeys(d.dimensao))
    fig, axs = plt.subplots(1, len(dims), figsize=(11, 3.4), sharey=True)
    for ax, dim in zip(axs, dims):
        s = d[d.dimensao == dim]
        x = np.arange(len(s))
        ax.bar(x - .2, s.TPR, .4, label="TPR (detecta alto risco)", color="#2c7fb8")
        ax.bar(x + .2, s.FPR, .4, label="FPR (alarme falso)", color="#fdae61")
        ax.set_xticks(x, [f"{g}\nn={int(n)}" for g, n in zip(s.grupo, s.n)], fontsize=6, rotation=30)
        ax.set_title(dim, fontsize=8.5)
    axs[0].legend(fontsize=6.5)
    axs[0].set_ylim(0, 1)
    fig.tight_layout()
    fig.savefig(FIGURES / f"03_tpr_fpr_{etapa}.png", dpi=150)
    return fig


def fig_eod():
    d = fair[(fair.modelo == REF) & (fair.variante == "sem_sensiveis") & (fair.alvo == "alvo")]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6), sharex=True)
    for ax, et in zip(axs, ["EF-AF", "EM"]):
        s = d[d.etapa == et]
        dims = list(dict.fromkeys(s.dimensao))
        for k, (cen, cor) in enumerate(zip(CEN, ["#2c7fb8", "#fd8d3c", "#d7301f"])):
            c = s[s.cenario == cen].set_index("dimensao").reindex(dims)
            y = np.arange(len(dims)) + (k - 1) * .25
            ax.errorbar(c.EOD, y, xerr=[(c.EOD - c.EOD_lo).clip(lower=0), (c.EOD_hi - c.EOD).clip(lower=0)],
                        fmt="o", color=cor, capsize=2, ms=4, label=cen)
        ax.set_yticks(range(len(dims)), dims, fontsize=7.5)
        ax.invert_yaxis()
        ax.axvline(.1, color="grey", ls="--", lw=.7)
        ax.set_title(f"{et}: EOD (maior diferença de TPR entre grupos)", fontsize=9.5)
        ax.set_xlabel("EOD, IC 95% bootstrap")
    axs[0].legend(fontsize=6.5)
    fig.tight_layout()
    fig.savefig(FIGURES / "03_eod_cenarios.png", dpi=150)
    return fig


def tab_perf(etapa):
    d = perf[(perf.etapa == etapa) & (perf.variante == "sem_sensiveis") & (perf.alvo == "alvo")]
    d = d[d.recorte == "Geral"].copy()
    d["cenario"] = pd.Categorical(d.cenario, CEN)
    d = d.sort_values(["cenario", "modelo"])
    return pd.DataFrame({"cenário": d.cenario.astype(str).map({CEN[0]: "2019", CEN[1]: "2022", CEN[2]: "2023–24"}), "modelo": d.modelo, "n": d.n.map(milhar),
                         "positivos": [n_pct(p, n) for p, n in zip(d.positivos, d.n)],
                         "AUC": d.auc.map(f3), "PR-AUC": d.pr_auc.map(f3), "precisão": d.precisao.map(f3),
                         "recall": d.recall.map(f3), "F1": d.f1.map(f3)})


def tab_recorte_rede():
    d = perf[(perf.cenario == "Teste 2019") & (perf.variante == "sem_sensiveis") & (perf.alvo == "alvo") &
             (perf.modelo == REF)]
    return pd.DataFrame({"etapa": d.etapa, "recorte": d.recorte, "n": d.n.map(milhar),
                         "positivos": [n_pct(p, n) for p, n in zip(d.positivos, d.n)],
                         "AUC": d.auc.map(f3), "recall": d.recall.map(f3), "precisão": d.precisao.map(f3)})


def tab_fair(etapa, cenario="Teste 2019", alvo="alvo", variante="sem_sensiveis"):
    d = fair[(fair.etapa == etapa) & (fair.cenario == cenario) & (fair.alvo == alvo) & (fair.variante == variante)]
    d = d[d.modelo == REF]
    return pd.DataFrame({"dimensão": d.dimensao, "grupos": d.grupos, "dif. taxa base": d.base_rate_diff.map(f2),
                         "DPD": d.DPD.map(f2), "EOD [IC95]": [f"{f2(e)} [{f2(l)}; {f2(h)}]" for e, l, h in
                                                             zip(d.EOD, d.EOD_lo, d.EOD_hi)],
                         "dif. FPR": d.FPR_diff.map(f2), "Eq. Odds": d.EqOdds.map(f2)})


def tab_confusao(etapa):
    """Matriz de confusão por grupo (VP, FP, FN, VN), reconstruída das taxas por grupo (teste 2019)."""
    d = grp[(grp.etapa == etapa) & (grp.cenario == "Teste 2019") & (grp.modelo == REF) &
            (grp.variante == "sem_sensiveis") & (grp.alvo == "alvo") &
            grp.dimensao.isin(["Localização", "Loc. diferenciada", "Rede", "Contexto municipal (IBGE)"])].copy()
    n = d.n.astype(int)
    pos = (d.base_rate * n).round().astype(int)
    vp = (d.TPR.fillna(0) * pos).round().astype(int)
    fp = (d.FPR.fillna(0) * (n - pos)).round().astype(int)
    fn, vn = pos - vp, n - pos - fp
    return pd.DataFrame({"dimensão": d.dimensao, "grupo": d.grupo, "n": n.map(milhar),
                         "VP": [n_pct(a, b) for a, b in zip(vp, n)], "FP": [n_pct(a, b) for a, b in zip(fp, n)],
                         "FN": [n_pct(a, b) for a, b in zip(fn, n)], "VN": [n_pct(a, b) for a, b in zip(vn, n)],
                         "precisão": [f2(a / (a + b)) if a + b else "–" for a, b in zip(vp, fp)]})


def tab_variantes(etapa):
    d = fair[(fair.etapa == etapa) & (fair.cenario == "Teste 2019") & (fair.alvo == "alvo")]
    p = d.pivot_table(index=["dimensao", "modelo"], columns="variante", values="EOD").reset_index()
    return pd.DataFrame({"dimensão": p.dimensao, "modelo": p.modelo, "EOD sem sensíveis": p.sem_sensiveis.map(f2),
                         "EOD com sensíveis": p.com_sensiveis.map(f2)})


def main():
    g = grp[(grp.etapa == "EF-AF") & (grp.cenario == "Teste 2019") & (grp.modelo == REF) &
            (grp.variante == "sem_sensiveis") & (grp.alvo == "alvo")].set_index("grupo")
    pg = lambda k, c: g.loc[k, c]
    pe = perf[(perf.recorte == "Geral") & (perf.variante == "sem_sensiveis") & (perf.alvo == "alvo")]
    auc = lambda et, cen: pe[(pe.etapa == et) & (pe.cenario == cen)].auc
    em = cortes[(cortes.etapa == "EM") & cortes.ano_desfecho.between(2016, 2019)]
    em_n, em_pos = f"{em.n.mean():.0f}", f"{em.positivos.mean():.0f}"
    priv = g.loc[ROTULO_PRIVADA]
    priv_pos = int(round(priv.base_rate * priv.n))

    r = Relatorio(SAIDA, "Análise 3: Modelagem preditiva e métricas de fairness")
    r.secao("Objetivo e desenho")
    r.paragrafo("Prever quais escolas estarão entre as de maior abandono no ano seguinte (t+1) e verificar se os "
                "modelos erram de forma diferente entre grupos de escolas. Três modelos: regressão logística, "
                "Random Forest e XGBoost.")
    r.itens(["Desfecho (decisão de 11/12/2026): escola no quartil superior (top 25%) de abandono em t+1, por ano e "
             "etapa. O corte acompanha o nível de cada ano (Tabela 1), o que absorve pandemia e regime novo. "
             "Escolas com abandono 0 nunca são positivas. Sensibilidade: corte absoluto ≥ 10%.",
             f"Etapas: EF-AF e EM, modeladas em separado. As duas foram viáveis (EM: ~{em_n} escolas por ano e ~{em_pos} "
             "positivos), então nenhuma foi descartada.",
             "Redes: nenhuma excluída. Desempenho também por recorte: geral, pública, Particular/Privada, "
             "estadual/federal e municipal.",
             "Divisão temporal (sem vazamento entre anos): treino com desfechos 2016–18; teste principal 2019. "
             "Robustez: modelo re-treinado em 2016–19 e avaliado em 2022 (features de 2021, pandemia) e 2023–24 "
             "(regime novo).",
             "Features (t): infraestrutura, matrículas, docentes, turmas, % de raça não declarada, histórico de "
             "rendimento/TDI e contexto municipal IBGE. Modelo principal SEM atributos sensíveis (localização, "
             "loc. diferenciada, rede, educação indígena); variante COM eles para comparação.",
             "Decisão do modelo: os 25% maiores escores de cada ano são 'alto risco' (mesma proporção do rótulo).",
             "Fairness (fairlearn): DPD (diferença de taxa de seleção), EOD (maior diferença de TPR = recall entre "
             "grupos), diferença de FPR e Equalized Odds (máximo das duas). IC 95% do EOD por bootstrap (300 "
             "réplicas). TPR só é calculado em grupos com ≥ 5 positivos; grupos com n < 20 ficam só descritivos."])

    r.secao("Principais resultados")
    r.itens([
        f"Desempenho bom e parecido entre modelos: AUC {auc('EF-AF', 'Teste 2019').min():.2f}–"
        f"{auc('EF-AF', 'Teste 2019').max():.2f} no EF-AF e {auc('EM', 'Teste 2019').min():.2f}–"
        f"{auc('EM', 'Teste 2019').max():.2f} no EM (2019). O histórico de rendimento da escola carrega quase tudo.",
        f"O erro é desigual. No EF-AF, o modelo detecta {pg('Rural', 'TPR'):.0%} das escolas rurais de alto risco, "
        f"mas só {pg('Urbana', 'TPR'):.0%} das urbanas (EOD ≈ {pg('Rural', 'TPR') - pg('Urbana', 'TPR'):.2f}). "
        f"Em contrapartida, gera mais alarmes falsos nas rurais (FPR {pg('Rural', 'FPR'):.0%} × {pg('Urbana', 'FPR'):.0%}).",
        "Padrão geral: o modelo aprende 'rural, pequena, municipal, município vulnerável = risco'. Escolas desses "
        "grupos são mais sinalizadas (inclusive por engano), e escolas urbanas, grandes e estaduais com abandono "
        "alto passam despercebidas. A injustiça aqui é de falsos negativos nos grupos 'favorecidos' e falsos "
        "positivos nos 'vulneráveis'.",
        "Tirar os atributos sensíveis das features quase não muda o EOD (Tabela 6): localização e rede são "
        "reconstruídas por proxies (tamanho, infraestrutura, contexto municipal). Isso motiva a Análise 4 (SHAP e proxies).",
        f"Robustez temporal: no EF-AF, a AUC cai pouco em 2022 e 2023–24 (~0,82), mas o EOD aumenta. No EM, a AUC "
        f"despenca em 2023–24 ({auc('EM', '2023–24 (regime novo)').min():.2f}–{auc('EM', '2023–24 (regime novo)').max():.2f}): "
        "com a progressão continuada, o histórico deixa de prever o desfecho. Modelos treinados antes de 2023 "
        "não servem para a rede estadual no regime novo.",
        f"Particular/Privada quase nunca está no top 25% ({priv_pos} de {int(priv.n)} escolas no EF-AF em 2019). Por isso as métricas "
        "dessa rede são descritivas e ela não distorce o EOD da dimensão rede."])

    r.secao("1. Definição do desfecho")
    c = cortes.copy()
    r.tabela(pd.DataFrame({"ano desfecho": c.ano_desfecho.astype(str), "etapa": c.etapa,
                           "corte p75 (%)": c.corte_p75.map(lambda x: f"{x:.1f}".replace(".", ",")),
                           "escolas": c.n.map(milhar), "alto risco": [n_pct(p, n) for p, n in zip(c.positivos, c.n)]}),
             "Tabela 1. Corte do quartil superior de abandono por ano e etapa", fonte=7)
    r.paragrafo("Em 2020 e 2023 os cortes do EM ficam abaixo de 1%. Nesses anos 'alto risco' significa só "
                "'abandono acima de zero', o que reforça por que esses períodos ficam fora da V1.")

    r.secao("2. Desempenho preditivo")
    r.figura(fig_desempenho(), "Figura 1. AUC por modelo e cenário (sem atributos sensíveis).")
    r.tabela(tab_perf("EF-AF"), "Tabela 2a. Desempenho EF-AF (positivos: % das escolas do cenário)", fonte=6.5)
    r.tabela(tab_perf("EM"), "Tabela 2b. Desempenho EM", fonte=6.5)
    r.tabela(tab_recorte_rede(), f"Tabela 3. Desempenho por recorte de rede, teste 2019 ({REF}). "
             "Recortes sem ≥ 5 positivos foram omitidos (Particular/Privada)", fonte=7)
    s = perf[(perf.alvo == "alvo_abs10")]
    r.paragrafo("Sensibilidade (corte absoluto ≥ 10%; os 3 modelos marcam a mesma fração de escolas que o rótulo): AUC "
                f"{s[s.etapa == 'EF-AF'].auc.min():.2f}–{s[s.etapa == 'EF-AF'].auc.max():.2f} no EF-AF e "
                f"{s[s.etapa == 'EM'].auc.min():.2f}–{s[s.etapa == 'EM'].auc.max():.2f} no EM, ou seja, a "
                "capacidade de ordenar escolas não depende do corte. Métricas de fairness desse cenário estão em "
                "reports/tables/03_fairness.csv (alvo_abs10).")

    r.secao("3. Fairness no teste 2019")
    r.figura(fig_tpr_fpr("EF-AF"), f"Figura 2. EF-AF, {REF}: TPR e FPR por grupo (2019).")
    r.tabela(tab_fair("EF-AF"), f"Tabela 4a. Métricas de fairness EF-AF, {REF}, 2019", fonte=7)
    r.figura(fig_tpr_fpr("EM"), f"Figura 3. EM, {REF}: TPR e FPR por grupo (2019).")
    r.tabela(tab_fair("EM"), f"Tabela 4b. Métricas de fairness EM, {REF}, 2019", fonte=7)
    r.itens(["Como ler: 'dif. taxa base' é a desigualdade real do desfecho (Análise 2). DPD próximo dela é o esperado "
             "de um modelo que acerta; por isso o DPD não serve sozinho como indicador de injustiça aqui.",
             "EOD é a métrica central: escolas de alto risco têm a mesma chance de ser detectadas em todos os grupos? "
             "Referência usual de alerta: EOD > 0,10.",
             "EM: loc. diferenciada não é avaliável (só o grupo 'Nenhuma' tem n ≥ 20) e a rede é quase só estadual. "
             f"Os IC do EM são largos (~{em_pos} positivos por ano)."])

    r.secao("3b. Matrizes de confusão por grupo")
    r.tabela(tab_confusao("EF-AF"), f"Tabela 4c. EF-AF, {REF}, 2019: VP/FP/FN/VN por grupo (% do grupo)", fonte=6.5)
    r.tabela(tab_confusao("EM"), f"Tabela 4d. EM, {REF}, 2019", fonte=6.5)
    r.itens(["EF-AF: alarmes falsos concentram-se em escolas rurais (14% das rurais × 2% das urbanas). Entre as "
             "escolas de alto risco, o modelo deixa passar 71% das urbanas (57 de 80) e 36% das rurais (308 de 861). "
             "A Análise 4 explica o porquê (SHAP por tipo de erro).",
             "EM: o padrão se inverte. As rurais e as de municípios mais vulneráveis (T3) têm mais alto risco não "
             "detectado (rurais: 24 de 52; T3: 27 de 49). Com ~120 escolas rurais, esses números são instáveis.",
             "Grupos com menos de 20 escolas (ex.: quilombola no EM, n = 1) aparecem só para transparência."])

    r.secao("4. Fairness ao longo do tempo")
    r.figura(fig_eod(), f"Figura 4. EOD por dimensão e cenário ({REF}). Linha tracejada: 0,10.")
    r.tabela(tab_fair("EF-AF", "2023–24 (regime novo)"), "Tabela 5. EF-AF, 2023–24 (regime novo)", fonte=7)

    r.secao("5. Atributos sensíveis: dentro ou fora do modelo?")
    r.paragrafo("A diferença é pequena e não tem sinal consistente. Remover o atributo ('fairness through "
                "unawareness') não resolve, porque a informação continua disponível por proxies.")
    r.tabela(tab_variantes("EF-AF"), "Tabela 6. EOD com e sem atributos sensíveis nas features, EF-AF 2019", fonte=7)

    r.secao("6. Limites")
    r.itens(["O desfecho é relativo (top 25%): uma escola pode ser 'alto risco' com abandono de 9% em 2019 e não "
             "em 2016. Isso é deliberado (ranking anual para priorizar apoio), mas deve ser dito a quem usar o modelo.",
             "Escolas pequenas (< 20 matrículas) têm desfecho ruidoso e são as mais sinalizadas (FPR alto, Figura 2).",
             "Sem ajuste de hiperparâmetros extensivo: os modelos são linhas de base razoáveis, não otimizados. "
             "Ganhos de AUC provavelmente pequenos diante do que já se tem.",
             "Nenhuma mitigação de viés foi aplicada ainda (ex.: limiares por grupo, ThresholdOptimizer). Isso pode "
             "entrar na Análise 5, junto com a matriz de riscos."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
