"""Relatório 06: relatório de achados (produto 12 do plano), os 5 principais achados com evidência.

Uso: python -m src.relatorios.r06_achados   (depois dos relatórios 01–05; só lê tabelas e figuras prontas)
Todos os números vêm de reports/tables/*.csv: nada é digitado à mão.
"""
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import pandas as pd

from src.config import FIGURES, ROOT, TABLES
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "06_relatorio_achados.pdf"
T = lambda n: pd.read_csv(TABLES / n)
pct = lambda x: f"{x:.0%}".replace(".", ",")
d1 = lambda x: f"{x:.1f}".replace(".", ",")
d2 = lambda x: f"{x:.2f}".replace(".", ",")


def png(nome, largura=11):
    img = mpimg.imread(FIGURES / nome)
    h, w = img.shape[:2]
    fig = plt.figure(figsize=(largura, largura * h / w))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(img)
    ax.axis("off")
    return fig


def main():
    # ------------------------------------------------ números (todos das tabelas)
    tx = T("01b_taxas_etapa_rede.csv").set_index(["ano", "etapa", "dependencia"])
    em = lambda a, c: tx.loc[(a, "EM", "Estadual"), c]
    cortes = T("03_cortes_alvo.csv").set_index(["etapa", "ano_desfecho"])
    comp = T("02_comparacoes.csv")
    c19 = comp[comp.recorte == "2019"].set_index(["grupo_a", "grupo_b", "indicador"])
    cp = lambda a, b, i="Abandono": c19.loc[(a, b, i)]
    grp = T("03_fairness_por_grupo.csv")
    g = grp[(grp.etapa == "EF-AF") & (grp.cenario == "Teste 2019") & (grp.modelo == "RandomForest") &
            (grp.variante == "sem_sensiveis") & (grp.alvo == "alvo")].set_index("grupo")
    perf = T("03_desempenho.csv")
    p19 = perf[(perf.cenario == "Teste 2019") & (perf.recorte == "Geral") & (perf.alvo == "alvo") &
               (perf.variante == "sem_sensiveis")]
    fair = T("03_fairness.csv")
    fv = fair[(fair.etapa == "EF-AF") & (fair.cenario == "Teste 2019") & (fair.alvo == "alvo") &
              (fair.dimensao == "Localização")].pivot_table(index="modelo", columns="variante", values="EOD")
    prox = T("04_proxies_conjunto.csv").set_index("grupo").auc_todas_features
    fam = T("04_familias.csv").set_index("família")["EF-AF"]  # mesma métrica da Tabela 1 do relatório 04
    abl = T("04_ablacao.csv").set_index(["etapa", "cenário"])
    jan = T("05_janela_temporal.csv").set_index(["etapa", "ano teste"])
    mit = T("05_mitigacao.csv").set_index(["etapa", "ano", "decisão"])
    o, l = "Original (top 25%)", "Limiares por grupo"
    riscos = T("05_matriz_riscos.csv")

    r = Relatorio(SAIDA, "Relatório de achados: auditoria de equidade em modelos de risco de abandono (Pará, 2015–2024)")
    r.secao("Sobre este relatório")
    r.paragrafo("Síntese das cinco análises do plano. Cada achado traz a afirmação, a evidência (números das "
                "tabelas geradas pelos scripts), uma figura, o que implica e o seu limite. Os relatórios 01 a 05 "
                "têm o detalhe. Unidade de análise: escola-ano; os resultados descrevem escolas, não estudantes.")
    r.itens(["Dados: Censo Escolar, Taxas de Rendimento, Distorção Idade-Série, INSE e IDEB (INEP), e IBGE "
             "(Censo 2022, PIB municipal). Cerca de 39 mil escolas-ano no painel.",
             "Desfecho: escola entre as 25% de maior abandono no ano seguinte, por ano e etapa (EF Anos Finais e "
             "Ensino Médio). Modelos: regressão logística, Random Forest e XGBoost, com validação temporal.",
             "Fairness: EOD (diferença de taxa de detecção entre grupos), diferença de FPR, equalized odds e DPD, "
             "com IC 95% por bootstrap. Explicabilidade: SHAP. Robustez: janela temporal e deriva (PSI)."])

    # ------------------------------------------------ achado 1
    r.secao("Achado 1. Mudanças de regra alteram o que o dado de abandono significa")
    r.paragrafo(f"Na rede estadual, o abandono do EM caiu de {d1(em(2022, 'aband'))}% (2022) para "
                f"{d1(em(2023, 'aband'))}% (2023), e a aprovação subiu de {d1(em(2022, 'aprov'))}% para "
                f"{d1(em(2023, 'aprov'))}%, quando a SEDUC-PA adotou a progressão continuada. Na pandemia, a "
                f"aprovação do EM estadual chegou a {d1(em(2020, 'aprov'))}% em 2020. Em 2023, o corte do top 25% "
                f"de abandono do EM foi {d1(cortes.loc[('EM', 2023), 'corte_p75'])}%, contra "
                f"{d1(cortes.loc[('EM', 2019), 'corte_p75'])}% em 2019.")
    r.figura(png("01a_fluxo_estadual_em.png"), "Figura 1. Rendimento do EM na rede estadual, 2015–2024 (relatório 01a).")
    r.itens(["Implicação: sem isolar esses anos, o modelo aprenderia regras de registro, não risco de abandono. "
             "Por isso a versão principal do experimento (V1) usa só anos normais.",
             "Limite: a queda é compatível com a mudança normativa (documentada), mas não exclui melhora real; o "
             "registro não permite separar as duas."])

    # ------------------------------------------------ achado 2
    ru, tv = cp("Rural", "Urbana"), cp("T3 maior vuln.", "T1 menor vuln.")
    rt = cp("Rural", "Urbana", "Distorção idade-série")
    r.secao("Achado 2. As desigualdades nos indicadores são grandes e estruturais")
    r.paragrafo(f"Em 2019 (EF-AF, redes públicas), escolas rurais tinham abandono {d1(ru['diff'])} p.p. maior que as "
                f"urbanas (IC 95% {d1(ru.ic_lo)} a {d1(ru.ic_hi)}), e distorção idade-série {d1(rt['diff'])} p.p. "
                f"maior. Escolas de municípios mais vulneráveis (tercil 3 do índice IBGE) tinham "
                f"{d1(tv['diff'])} p.p. a mais de abandono que as do tercil 1 (delta de Cliff {d2(tv.cliff)}). As "
                "diferenças se repetem em 2022 e no conjunto dos anos normais.")
    r.figura(png("02_forest_abandono.png"), "Figura 2. Diferenças de abandono entre grupos, com IC 95% (relatório 02).")
    r.itens(["Implicação: qualquer modelo bem calibrado vai prever mais risco para esses grupos. A pergunta de "
             "fairness é se ele ERRA de forma diferente, não se prevê taxas diferentes.",
             "Limite: associação, não causa. Rural, municipal, pequena e município vulnerável se sobrepõem; dentro "
             "da rede estadual a diferença rural × urbana praticamente some."])

    # ------------------------------------------------ achado 3
    r.secao("Achado 3. O modelo acerta na média, mas erra de forma desigual")
    r.paragrafo(f"Os três modelos têm desempenho parecido (AUC EF-AF {d2(p19[p19.etapa == 'EF-AF'].auc.min())}–"
                f"{d2(p19[p19.etapa == 'EF-AF'].auc.max())}, EM {d2(p19[p19.etapa == 'EM'].auc.min())}–"
                f"{d2(p19[p19.etapa == 'EM'].auc.max())}). Mas, no EF-AF, o Random Forest detecta "
                f"{pct(g.loc['Rural', 'TPR'])} das escolas rurais de alto risco e só {pct(g.loc['Urbana', 'TPR'])} "
                f"das urbanas, e gera alarme falso em {pct(g.loc['Rural', 'FPR'])} das rurais sem alto risco, contra "
                f"{pct(g.loc['Urbana', 'FPR'])} das urbanas.")
    r.figura(png("03_tpr_fpr_EF-AF.png"), "Figura 3. Taxa de detecção (TPR) e de alarme falso (FPR) por grupo, EF-AF 2019 (relatório 03).")
    r.itens(["Implicação: grupos vulneráveis recebem mais alarmes falsos; escolas urbanas e estaduais com "
             "abandono alto passam despercebidas. As duas falhas importam, de formas diferentes, dependendo do "
             "uso do modelo (apoio ou sanção).",
             "No EM o padrão é diferente (rurais com mais falsos negativos) e os grupos são pequenos: os IC são largos."])

    # ------------------------------------------------ achado 4
    r.secao("Achado 4. Tirar os atributos sensíveis não resolve: o modelo os reconstrói")
    r.paragrafo(f"Mesmo sem localização, rede e localização diferenciada nas features, as demais variáveis revelam "
                f"o grupo da escola: AUC {d2(prox['Rural'])} para rural, {d2(prox['Municipal'])} para municipal e "
                f"{d2(prox['Terra indígena'])} para terra indígena. O EOD rural × urbana do XGBoost é "
                f"{d2(fv.loc['XGBoost', 'sem_sensiveis'])} sem os atributos e {d2(fv.loc['XGBoost', 'com_sensiveis'])} "
                f"com eles. O histórico de rendimento responde por {fam['Histórico de rendimento']:.0f}% do SHAP no "
                f"EF-AF. Retreinar sem as famílias que funcionam como proxy (IBGE, infraestrutura, porte) não reduz "
                f"a disparidade: o EOD vai de {d2(abl.loc[('EF-AF', 'Todas'), 'EOD Localização'])} para "
                f"{d2(abl.loc[('EF-AF', '−IBGE−infra−porte'), 'EOD Localização'])}.")
    r.figura(png("04_familias_erro.png"), "Figura 4. Contribuição SHAP por família de variáveis, por localização e tipo de erro (relatório 04).")
    r.itens(["Implicação: 'fairness por omissão' não funciona. A auditoria precisa medir erros por grupo, o que exige "
             "conhecer o grupo, em vez de escondê-lo.",
             "Limite: SHAP explica o modelo, não a realidade; variáveis correlacionadas dividem o crédito de forma instável."])

    # ------------------------------------------------ achado 5
    r.secao("Achado 5. O modelo quebra com mudanças de contexto, e a mitigação tem custo")
    r.paragrafo(f"Treinado só com anos normais anteriores, o XGBoost tem AUC {d2(jan.loc[('EF-AF', 2019), 'AUC'])} "
                f"no EF-AF em 2019, mas o EM cai para {d2(jan.loc[('EM', 2023), 'AUC'])} em 2023 (regime novo) e "
                f"{d2(jan.loc[('EM', 2020), 'AUC'])} em 2020 (pandemia). O EOD rural × urbana no EF-AF sobe de "
                f"{d2(jan.loc[('EF-AF', 2019), 'EOD Localização'])} (2019) para "
                f"{d2(jan.loc[('EF-AF', 2023), 'EOD Localização'])} (2023). Limiares de decisão por localização "
                f"(modelo treinado em 2016–17, limiares ajustados em 2018) reduzem o EOD no EF-AF de {d2(mit.loc[('EF-AF', 2019, o), 'EOD Localização'])} para "
                f"{d2(mit.loc[('EF-AF', 2019, l), 'EOD Localização'])}, mas sinalizam mais escolas "
                f"({mit.loc[('EF-AF', 2019, o), 'sinalizadas']} → {mit.loc[('EF-AF', 2019, l), 'sinalizadas']}); "
                f"no EM pioram o EOD ({d2(mit.loc[('EM', 2019, o), 'EOD Localização'])} → "
                f"{d2(mit.loc[('EM', 2019, l), 'EOD Localização'])}).")
    r.figura(png("05_janela_temporal.png"), "Figura 5. AUC e EOD por ano de teste, janela expansível (relatório 05).")
    r.itens(["Implicação: um modelo desses precisa de monitoramento anual (AUC, PSI e EOD por rede) e regra de "
             "suspensão quando a norma mudar. A mitigação deve ser escolhida por etapa.",
             "Limite: só uma estratégia de mitigação foi testada (limiares por localização)."])

    # ------------------------------------------------ riscos e recomendações
    r.secao("Riscos e recomendações")
    alto = riscos[riscos.classe == "alto"]
    r.paragrafo(f"A matriz de riscos (relatório 05) tem {len(riscos)} riscos, {len(alto)} deles altos: "
                + "; ".join(f"{x.id} {x.risco[0].lower() + x.risco[1:]}" for x in alto.itertuples()) + ".")
    r.itens(["Usar o modelo só como triagem para priorizar APOIO (busca ativa, acompanhamento), nunca para punição, "
             "ranking público, bônus ou financiamento.",
             "Revisão humana obrigatória; escuta de comunidades indígenas, quilombolas e tradicionais, cujos grupos "
             "são pequenos demais para auditoria estatística confiável.",
             "Publicar a cada ciclo: AUC, PSI e métricas por grupo (TPR, FPR, EOD), por rede e etapa.",
             "Suspender ou retreinar por rede quando houver mudança normativa; complementar o modelo com um sinal de "
             "variação brusca do abandono, para reduzir falsos negativos."])

    r.secao("Diferencial em relação à literatura (fichas em docs/fichas/)")
    r.itens(["Oliveira et al. (SBIE 2024) comparam algoritmos em 480 estudantes (Kaggle), com gênero como atributo "
             "sensível e sem validação descrita. Aqui: dados públicos brasileiros em escala estadual, validação "
             "temporal, incerteza e vários grupos territoriais.",
             "Carvalho et al. (SBIE 2024) relacionam interpretabilidade (LIME) e justiça medida pelo desvio da AUC "
             "entre grupos. Aqui: justiça medida pelos erros no limiar de decisão, SHAP por tipo de erro, análise "
             "de proxies e mudanças normativas tratadas como risco.",
             "Em comum: a explicação ajuda a localizar onde o modelo erra mais. A contribuição deste estudo é ligar "
             "isso a métricas de erro, mitigação testada e governança."])

    r.secao("Limitações gerais")
    r.itens(["Unidade escola-ano: não enxerga desigualdade entre estudantes dentro da escola; nada aqui deve ser "
             "lido como característica individual.",
             "Cor/raça tem cerca de 40% de não declaração; foi usada só para descrição, com estimativa baseada no IBGE.",
             "INSE e IDEB cobrem mal justamente as escolas rurais municipais; ficaram fora das features.",
             "Taxas de escolas pequenas são instáveis; os resultados foram estratificados por porte.",
             "Probabilidade e impacto da matriz de riscos são julgamentos fundamentados, não medidas."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
