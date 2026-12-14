"""Relatório 08 (Fase 3): protocolo de governança em ação e model card.

Uso: python -m src.governanca && python -m src.relatorios.r08_governanca
Gera: reports/pdf/08_governanca.pdf e docs/governanca/model_card.md (números lidos das tabelas).
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import FIGURES, ROOT, TABLES
from src.governanca import MIN_POSITIVOS, MUDANCAS, PORTOES
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "08_governanca.pdf"
CARD = ROOT / "docs" / "governanca" / "model_card.md"
T = lambda n: pd.read_csv(TABLES / n)
f2 = lambda x: "–" if pd.isna(x) else f"{x:.2f}".replace(".", ",")
CORES = {"verde": "#74c476", "amarelo": "#fed976", "vermelho": "#fb6a4a", "cinza": "#d9d9d9", "info": "white"}


def fig_semaforo(m):
    m = m[(m.rede != "Todas") & (m.cor != "info") & (m.portao != "—")].copy()
    m["linha"] = m.etapa + " · " + m.rede
    linhas = list(dict.fromkeys(m.linha))
    portoes = list(dict.fromkeys(m.portao))
    anos = sorted(m.ano.unique())
    fig, axs = plt.subplots(1, len(linhas), figsize=(11, 3.6), sharey=True)
    for ax, l in zip(axs, linhas):
        s = m[m.linha == l]
        for i, p in enumerate(portoes):
            for j, a in enumerate(anos):
                x = s[(s.portao == p) & (s.ano == a)]
                c = x.cor.iloc[0] if len(x) else "cinza"
                v = x.valor.iloc[0] if len(x) else np.nan
                ax.add_patch(plt.Rectangle((j, i), .95, .9, color=CORES[c]))
                txt = "" if pd.isna(v) else (f"{int(v)}" if p.startswith(("G4", "G6")) else f"{v:.2f}")
                ax.text(j + .47, i + .45, txt, ha="center", va="center", fontsize=6.5)
        ax.set_xlim(0, len(anos))
        ax.set_ylim(0, len(portoes))
        ax.set_xticks(np.arange(len(anos)) + .47, anos, fontsize=7)
        ax.set_yticks(np.arange(len(portoes)) + .45, [p.split(" (")[0] for p in portoes], fontsize=7)
        ax.invert_yaxis()
        ax.set_title(l, fontsize=9)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(FIGURES / "08_semaforo.png", dpi=150)
    return fig


def model_card():
    perf = T("03_desempenho.csv")
    p = perf[(perf.cenario == "Teste 2019") & (perf.variante == "sem_sensiveis") & (perf.alvo == "alvo") &
             (perf.modelo == "XGBoost") & (perf.recorte == "Geral")].set_index("etapa")
    g = T("03_fairness_por_grupo.csv")
    g = g[(g.cenario == "Teste 2019") & (g.variante == "sem_sensiveis") & (g.alvo == "alvo") & (g.modelo == "XGBoost") &
          (g.dimensao == "Localização")].set_index(["etapa", "grupo"])
    jan = T("05_janela_temporal.csv").set_index(["etapa", "ano teste"])
    t7 = T("07b_testes.csv").set_index(["estratégia", "ano"])
    dec = T("08_decisoes.csv")
    E5q = "E5q Frações por grupo, recalculadas no ano"

    linhas = ["# Model card: risco de abandono escolar, escola-ano (Pará)", "",
              "*Gerado por `src/relatorios/r08_governanca.py` a partir das tabelas do projeto. Não editar à mão.*", "",
              "## Finalidade",
              "Triagem anual de escolas para **apoio** (busca ativa, acompanhamento). Proibido para sanção, ranking, "
              "bônus ou financiamento, e para inferências sobre estudantes. Ver `protocolo_governanca.md`.", "",
              "## Modelo",
              "- XGBoost (400 árvores, profundidade 4), sem atributos sensíveis como feature; semente 42.",
              "- Desfecho: escola no quartil superior (top 25%) de abandono em t+1, por ano e etapa (EF-AF e EM).",
              "- Features (ano t): histórico de rendimento e distorção, matrículas, docentes, turmas, infraestrutura, "
              "% de raça não declarada e contexto municipal (IBGE).",
              "- Decisão recomendada: fração por grupo de localização, recalculada a cada ano (E5q, Fase 2).", "",
              "## Dados",
              "Censo Escolar, Taxas de Rendimento e Distorção Idade-Série (INEP), 2015–2024; IBGE (Censo 2022, PIB "
              "municipal). Treino só com anos normais (pandemia 2020–21 e regime novo 2023–24 isolados).", "",
              "## Desempenho (teste 2019)", "",
              "| Etapa | Escolas | Alto risco | AUC | Recall | Precisão |", "|---|---|---|---|---|---|"]
    for et in ["EF-AF", "EM"]:
        r = p.loc[et]
        linhas.append(f"| {et} | {int(r.n)} | {int(r.positivos)} | {f2(r.auc)} | {f2(r.recall)} | {f2(r.precisao)} |")
    linhas += ["", "## Equidade (teste 2019, decisão top 25% sem mitigação)", "",
               "| Etapa | Grupo | Escolas | TPR (detecção) | FPR (alarme falso) |", "|---|---|---|---|---|"]
    for (et, gr), r in g.iterrows():
        linhas.append(f"| {et} | {gr} | {int(r.n)} | {f2(r.TPR)} | {f2(r.FPR)} |")
    linhas += ["",
               f"Com a decisão recomendada (E5q), o EOD rural × urbana no EF-AF foi {f2(t7.loc[(E5q, 2019), 'EOD localização'])} "
               f"(2019), {f2(t7.loc[(E5q, 2022), 'EOD localização'])} (2022), {f2(t7.loc[(E5q, 2023), 'EOD localização'])} "
               f"(2023) e {f2(t7.loc[(E5q, 2024), 'EOD localização'])} (2024).", "",
               "## Robustez temporal (AUC, treino só com anos normais anteriores)", "",
               "| Etapa | 2019 | 2020 | 2022 | 2023 | 2024 |", "|---|---|---|---|---|---|"]
    for et in ["EF-AF", "EM"]:
        linhas.append(f"| {et} | " + " | ".join(f2(jan.loc[(et, a), "AUC"]) for a in [2019, 2020, 2022, 2023, 2024]) + " |")
    linhas += ["", "## Situação no último ciclo avaliado (monitor de governança)", "",
               "| Etapa | Rede | Ano | Antes do uso | Auditoria posterior |", "|---|---|---|---|---|"]
    for r in dec[dec.ano == dec.ano.max()].itertuples():
        linhas.append(f"| {r.etapa} | {r.rede} | {r.ano} | {r.antes_do_uso} | {r.auditoria_posterior} |")
    linhas += ["", "## Limites conhecidos",
               "- Não detecta escolas cujo abandono sobe sem aviso (histórico neutro): falsos negativos urbanos.",
               "- Grupos quilombola e terra indígena têm poucas escolas de alto risco: avaliação estatística instável.",
               "- Inválido para a rede estadual a partir de 2023 (progressão continuada).",
               "- Cor/raça, INSE e IDEB não são usados como features (cobertura ou declaração insuficiente).",
               "- Unidade escola-ano: não descreve estudantes.", ""]
    CARD.write_text("\n".join(linhas), encoding="utf-8")


def main():
    m, dec = T("08_monitor.csv"), T("08_decisoes.csv")
    model_card()
    r = Relatorio(SAIDA, "Fase 3: Protocolo de governança algorítmica")
    r.secao("O que é esta fase")
    r.paragrafo("Transformar as evidências das Análises 1–5 e da Fase 2 em um protocolo de uso responsável: "
                "finalidade, papéis, critérios objetivos (portões) para usar, suspender ou mitigar o modelo a cada "
                "ano, transparência, contestação e cuidado com povos e comunidades tradicionais. O texto completo "
                "está em docs/governanca/protocolo_governanca.md; aqui estão o resumo e o protocolo aplicado aos "
                "dados de 2019 a 2024.")
    r.itens(["Finalidade: triagem para APOIO. Proibido para sanção, ranking, bônus, financiamento ou inferência "
             "sobre estudantes.",
             "Papéis: dono do modelo, equipe técnica, comitê de equidade (com representantes de escolas rurais, "
             "indígenas e quilombolas), escolas e comunidades, auditoria externa anual.",
             "Revisão humana obrigatória antes de qualquer ação; contestação aberta às escolas.",
             "Model card publicado e regenerado a cada ciclo (docs/governanca/model_card.md)."])

    r.secao("Portões (critérios de uso)")
    r.tabela(pd.DataFrame([
        ["Antes do uso", "G6 Mudança normativa", "registro por etapa × rede", "vigente: suspender"],
        ["Antes do uso", "G2 Deriva", "PSI do histórico", f"> {PORTOES['G2 deriva (PSI máx. do histórico)'][1]}: revisão caso a caso"],
        ["Antes do uso", "G4 Grupos pequenos", f"< {MIN_POSITIVOS} escolas de alto risco", "avaliação qualitativa"],
        ["Antes do uso", "G5 Orçamento", "% sinalizadas na etapa", "fora de 25% ± 6 p.p."],
        ["Depois (t+1)", "G1 Desempenho", "AUC por etapa × rede", "< 0,65: re-treinar"],
        ["Depois (t+1)", "G3 Equidade", "EOD rural × urbana", "> 0,20: mitigar"]],
        columns=["momento", "portão", "medida", "vermelho"]), "Tabela 1. Portões do protocolo e regra do vermelho (limites completos em src/governanca.py e no protocolo)", fonte=6.5)
    r.paragrafo("AUC e EOD dependem do desfecho, publicado só um ano depois. Por isso o protocolo separa o que é "
                "verificável antes do uso (mudança de regra, deriva, grupos pequenos, orçamento) do que entra na "
                "auditoria posterior.")

    r.secao("O protocolo aplicado a 2019–2024")
    r.figura(fig_semaforo(m), "Figura 1. Semáforo dos portões por etapa × rede e ano (modelo treinado só com anos "
             "normais anteriores, decisão top 25% sem mitigação). EM municipal não aparece: recorte pequeno demais.")
    for col, tit in [("antes_do_uso", "Tabela 2. Decisão antes do uso"),
                     ("auditoria_posterior", "Tabela 3. Ação após a auditoria posterior")]:
        curto = {"Usar com revisão caso a caso": "revisão caso a caso", "Usar com revisão reforçada": "revisão reforçada",
                 "re-treinar/suspender, aplicar mitigação": "re-treinar + mitigar", "aplicar mitigação": "mitigar"}
        dd = dec[~dec.antes_do_uso.str.startswith("Não avaliável")].assign(**{col: lambda x: x[col].replace(curto)})
        pv = dd.pivot_table(index=["etapa", "rede"], columns="ano", values=col, aggfunc="first").reset_index()
        pv.columns = [str(c) for c in pv.columns]
        r.tabela(pv, tit, fonte=6.2)
    faixa = lambda et, rede, portao, anos: (lambda v: f"{f2(v.min())}–{f2(v.max())}")(
        m[(m.etapa == et) & (m.rede == rede) & m.portao.str.startswith(portao) & m.ano.isin(anos)].valor)
    r.itens(["O protocolo teria suspendido o modelo para a rede estadual a partir de 2023 (G6), antes de qualquer "
             f"dado novo, exatamente onde a AUC do EM caiu para {faixa('EM', 'Estadual', 'G1', [2023, 2024])} "
             "em 2023–24 (portão G1 vermelho na auditoria).",
             "Na rede municipal do EF-AF (a maior parte das escolas), o modelo pode ser usado, mas a auditoria "
             "pede mitigação em todos os anos (G3 vermelho): sem ela, o EOD rural × urbana fica em "
             f"{faixa('EF-AF', 'Municipal', 'G3', m.ano.unique())}.",
             "A deriva (G2) aparece já na pandemia (2022, features de 2021): o protocolo pede revisão caso a caso "
             "nesses anos, em vez de uso automático.",
             "Grupos com poucas escolas de alto risco (G4) aparecem todos os anos na rede estadual: ali a avaliação "
             "precisa ser qualitativa."])
    r.paragrafo("Mudanças normativas registradas (G6): " + "; ".join(
        f"{x['etapa']} {x['rede']} desde {x['desde']}: {x['o que']}" for x in MUDANCAS) + ".")

    r.secao("Mitigação recomendada (da Fase 2)")
    t7 = T("07b_testes.csv").set_index(["estratégia", "ano"])
    E5q = "E5q Frações por grupo, recalculadas no ano"
    r.itens([f"Padrão: fração por grupo recalculada a cada ciclo (E5q). EOD EF-AF {f2(t7.loc[(E5q, 2022), 'EOD localização'])} "
             f"(2022), {f2(t7.loc[(E5q, 2023), 'EOD localização'])} (2023), {f2(t7.loc[(E5q, 2024), 'EOD localização'])} "
             "(2024), mantendo 25% de escolas sinalizadas. Usa a localização na decisão: regra publicada.",
             "Alternativa sem usar o grupo na decisão: reponderação no treino, com re-treino anual.",
             "Não usar: cota igual por grupo, remoção de atributos como solução, limiares de escore fixos.",
             "Auditar sempre o cruzamento com localização diferenciada; mitigar o cruzamento só com tamanho suficiente."])

    r.secao("Transparência, contestação e comunidades")
    r.itens(["Escolas sinalizadas recebem o motivo em linguagem simples (principais contribuições por família de "
             "variáveis) e a informação de que se trata de triagem para apoio.",
             "Contestação aberta ao comitê de equidade, com resposta registrada. Referência a verificar pela "
             "assessoria jurídica: LGPD (Lei 13.709/2018), art. 20 (revisão de decisões automatizadas) e art. 14 "
             "(crianças e adolescentes), embora o modelo use dados agregados de escolas.",
             "Territórios indígenas e quilombolas: decisões não automatizadas; discussão com as comunidades e suas "
             "organizações. Referência a verificar: consulta livre, prévia e informada (Convenção 169 da OIT).",
             "Desativação: uso para sanção; G1 vermelho em dois ciclos após re-treino; ou decisão do comitê de "
             "que os danos superam o benefício."])

    r.secao("Limites desta proposta")
    r.itens(["Os limites dos portões (0,75; 0,10; 0,25 etc.) são convenções fundamentadas nas evidências, não "
             "normas: devem ser revistos pelo comitê e registrados.",
             "O protocolo não substitui avaliação jurídica nem consulta às comunidades; indica onde elas são necessárias.",
             f"O monitor simula o uso com o modelo base (sem mitigação). Com a mitigação E5q, o EOD do EF-AF inteiro "
             f"caiu para {f2(min(t7.loc[(E5q, a), 'EOD localização'] for a in (2022, 2023, 2024)))}–{f2(max(t7.loc[(E5q, a), 'EOD localização'] for a in (2022, 2023, 2024)))} "
             "em 2022–24 (relatório 07b); o efeito só na rede municipal não foi medido.",
             "O portão G5 (orçamento) fica sempre verde aqui, porque a decisão 'top 25%' fixa 25% por construção. "
             "Ele só testa algo quando a regra é por grupo (E5/E5q), cujo orçamento pode escorregar.",
             "Não foi testado em operação real: não há dados de efeito das ações de apoio sobre o abandono."])
    r.salvar()
    print(f"PDF: {SAIDA}\nModel card: {CARD}")


if __name__ == "__main__":
    main()
