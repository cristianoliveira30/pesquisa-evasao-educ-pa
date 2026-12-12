"""Relatório 01b: períodos atípicos (pandemia 2020–21 e regime novo 2023–24) isolados.

Uso: python -m src.relatorios.r01b_periodos_atipicos
Requer: data/interim/*.parquet (src.preparar) e data/processed/painel_escola_ano.parquet (src.painel).
"""
import duckdb
import matplotlib.pyplot as plt
import pandas as pd

from src.config import (ANOS_DESFECHO, DATA_INTERIM, DATA_PROCESSED, FIGURES, ROOT, ROTULO_PRIVADA, TABLES)
from src.relatorios.formato import colunas_pct, n_pct
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "01b_periodos_atipicos.pdf"
REND = DATA_INTERIM / "rendimento_pa.parquet"
CENSO = DATA_INTERIM / "censo_escolas_pa.parquet"
TDI = DATA_INTERIM / "distorcao_pa.parquet"
PAINEL = DATA_PROCESSED / "painel_escola_ano.parquet"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
CORES = {"Estadual": "#c0392b", "Municipal": "#2c7fb8"}
sql = lambda s: duckdb.connect().sql(s).df()


def salvar(df, nome):
    df.to_csv(TABLES / f"01b_{nome}.csv", index=False)
    return df


def sombrear(ax):
    ax.axvspan(2019.5, 2021.5, color="orange", alpha=.15, label="Pandemia")
    ax.axvspan(2022.5, 2024.5, color="red", alpha=.07, label="Regime novo (estadual)")


# ------------------------------------------------------------------ dados
def taxas():
    """Taxas médias por etapa × rede, 2015–2024, com n e % de escolas com taxa zero."""
    partes = []
    for etapa, suf in [("EF-AI", "FUN_AI"), ("EF-AF", "FUN_AF"), ("EM", "MED")]:
        partes.append(sql(f"""
            SELECT NU_ANO_CENSO ano, '{etapa}' etapa, NO_DEPENDENCIA dependencia, count(TX_ABAND_{suf}) n,
                   round(avg(TX_APROV_{suf}),1) aprov, round(avg(TX_REPROV_{suf}),1) reprov,
                   round(avg(TX_ABAND_{suf}),1) aband,
                   round(100*avg((TX_REPROV_{suf}=0)::INT),1) pct_esc_reprov_zero,
                   round(100*avg((TX_ABAND_{suf}=0)::INT),1) pct_esc_aband_zero
            FROM '{REND}' WHERE NO_DEPENDENCIA IN ('Estadual','Municipal') AND TX_ABAND_{suf} IS NOT NULL
            GROUP BY 1,2,3"""))
    return salvar(pd.concat(partes).sort_values(["etapa", "dependencia", "ano"]), "taxas_etapa_rede")


def matriculas():
    return salvar(sql(f"""
        SELECT NU_ANO_CENSO::INT ano,
               sum(TRY_CAST(QT_MAT_FUND_AI AS INT)) mat_ef_ai, sum(TRY_CAST(QT_MAT_FUND_AF AS INT)) mat_ef_af,
               sum(TRY_CAST(QT_MAT_MED AS INT)) mat_em, sum(TRY_CAST(QT_MAT_EJA AS INT)) mat_eja
        FROM '{CENSO}' WHERE TP_SITUACAO_FUNCIONAMENTO='1' AND TP_DEPENDENCIA IN ('2','3')
        GROUP BY 1 ORDER BY 1"""), "matriculas")


def distorcao():
    return salvar(sql(f"""SELECT NU_ANO_CENSO ano, NO_DEPENDENCIA dependencia,
            count(TDI_FUN_AF) n, round(avg(TDI_FUN_AF),1) tdi_af, round(avg(TDI_MED),1) tdi_em
            FROM '{TDI}' WHERE NO_DEPENDENCIA IN ('Estadual','Municipal') GROUP BY 1,2 ORDER BY 2,1"""), "distorcao")


def persistencia():
    """Quanto o abandono de t prevê o de t+1 (Spearman), por par de anos e rede."""
    return salvar(sql(f"""
        SELECT ano_desfecho, ano_desfecho-1 || '→' || ano_desfecho par, periodo_desfecho, dependencia,
               count(*) n, round(corr(rank_t, rank_y), 2) spearman
        FROM (SELECT *, rank() OVER (PARTITION BY ano_desfecho, dependencia ORDER BY t_aband_af) rank_t,
                        rank() OVER (PARTITION BY ano_desfecho, dependencia ORDER BY y_aband_af) rank_y
              FROM '{PAINEL}' WHERE t_aband_af IS NOT NULL AND y_aband_af IS NOT NULL
                AND dependencia IN ('Estadual','Municipal'))
        GROUP BY ALL ORDER BY dependencia, ano_desfecho"""), "persistencia_abandono_af")


def versoes():
    linhas = []
    for k, anos in ANOS_DESFECHO.items():
        col = "em_" + k.split("_")[0]
        n = sql(f"""SELECT count(*) n, count(y_aband_af) n_af, count(y_aband_em) n_em,
                    sum(flag_regime_novo::INT) regime_novo, sum(flag_pandemia_desfecho::INT) pand_desf,
                    sum(flag_pandemia_features::INT) pand_feat FROM '{PAINEL}' WHERE {col}""").iloc[0]
        anos_txt = {"V1_normal": "16–19, 22", "V2_com_regime_novo": "16–19, 22–24", "V3_completa": "16–24"}[k]
        linhas.append([k.split("_")[0], anos_txt, *map(int, n.values)])
    return salvar(pd.DataFrame(linhas, columns=["versão", "anos de desfecho", "escola-ano", "com EF-AF", "com EM",
                                                "regime novo", "pandemia (desfecho)", "pandemia (features)"]), "versoes")


# ------------------------------------------------------------------ figuras
def fig_taxas(tx):
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.8), sharey=True)
    for ax, etapa in zip(axs, ["EF-AI", "EF-AF", "EM"]):
        for dep in ["Estadual", "Municipal"]:
            d = tx[(tx.etapa == etapa) & (tx.dependencia == dep)]
            if d.n.sum() < 50:
                continue
            ax.plot(d.ano, d.aband, marker="o", color=CORES[dep], label=f"{dep} abandono")
            ax.plot(d.ano, d.reprov, marker="x", ls="--", color=CORES[dep], alpha=.6, label=f"{dep} reprovação")
        sombrear(ax)
        ax.set_title(etapa)
        ax.set_xticks(range(2015, 2025, 2))
    axs[0].set_ylabel("% (média entre escolas)")
    axs[1].legend(fontsize=6.5, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIGURES / "01b_taxas_etapa_rede.png", dpi=150)
    return fig


def fig_zeros(tx):
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for (etapa, dep), d in tx[tx.etapa.isin(["EF-AF", "EM"])].groupby(["etapa", "dependencia"]):
        if d.n.sum() < 50:
            continue
        ax.plot(d.ano, d.pct_esc_reprov_zero, marker="o", label=f"{etapa} {dep}",
                color=CORES[dep], ls="-" if etapa == "EF-AF" else ":")
    sombrear(ax)
    ax.set_xticks(range(2015, 2025))
    ax.set_ylabel("% das escolas")
    ax.set_title("Escolas com reprovação ZERO na etapa")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(FIGURES / "01b_escolas_reprovacao_zero.png", dpi=150)
    return fig


def fig_matriculas(mt):
    fig, ax = plt.subplots(figsize=(11, 3.4))
    for col, rot in [("mat_ef_ai", "EF Anos Iniciais"), ("mat_ef_af", "EF Anos Finais"), ("mat_em", "Ensino Médio"),
                     ("mat_eja", "EJA")]:
        base = mt.loc[mt.ano == 2019, col].iloc[0]
        ax.plot(mt.ano, 100 * mt[col] / base, marker="o", label=f"{rot} (2019 = {base/1e3:,.0f} mil)".replace(",", "."))
    sombrear(ax)
    ax.axhline(100, color="black", lw=.6)
    ax.set_xticks(range(2015, 2025))
    ax.set_ylabel("índice (2019 = 100)")
    ax.set_title("Matrículas nas redes públicas (estadual + municipal)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "01b_matriculas.png", dpi=150)
    return fig


def fig_persistencia(ps):
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for dep in ["Municipal", "Estadual"]:
        d = ps[ps.dependencia == dep]
        ax.plot(d.ano_desfecho, d.spearman, marker="o", color=CORES[dep], label=dep)
        for x, y, n in zip(d.ano_desfecho, d.spearman, d.n):
            ax.annotate(f"n={n_pct(n, ps[ps.ano_desfecho == x].n.sum(), 0)}", (x, y), textcoords="offset points", xytext=(0, 7), ha="center",
                        fontsize=6, color=CORES[dep])
    sombrear(ax)
    ax.axhline(0, color="black", lw=.6)
    ax.set_xticks(d.ano_desfecho, d.par, fontsize=8)
    ax.set_ylabel("Spearman (abandono t × t+1)")
    ax.set_title("Persistência do abandono EF-AF entre anos: quanto o passado prevê o futuro")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "01b_persistencia.png", dpi=150)
    return fig


# ------------------------------------------------------------------ relatório
def main():
    tx, mt, td, ps, vs = taxas(), matriculas(), distorcao(), persistencia(), versoes()
    r = Relatorio(SAIDA, "Análise 1b: Períodos atípicos isolados (pandemia 2020–21 e regime novo 2023–24)")

    r.secao("1. Por que isolar esses períodos")
    r.paragrafo("O modelo quer prever RISCO DE ABANDONO. Em dois períodos, a taxa registrada pelo INEP mede também "
                "outra coisa: mudanças de regra, de calendário e de registro. Se esses anos entrarem misturados no "
                "treino, o modelo aprende essas regras, e não o risco. Isolar não é descartar: os dados ficam no "
                "painel, marcados, e entram nas versões V2 e V3 para medir o efeito.")
    r.itens([
        "PANDEMIA (2020–21): no Pará, as aulas presenciais da rede estadual foram suspensas em 18/03/2020, não "
        "voltaram em 2020 e só retornaram de forma híbrida em agosto de 2021. Nacionalmente, o Parecer CNE/CP "
        "11/2020 recomendou evitar reprovação e abandono, e a Lei 14.040/2020 permitiu um 'continuum' 2020–21 "
        "(duas séries tratadas como uma). Resultado esperado: em 2020, aprovação quase automática; em 2021, o "
        "abandono reaparece com força (alunos que não voltaram).",
        "REGIME NOVO (2023–24): progressão continuada em ciclos na rede estadual do Pará e metas de aprovação "
        "(Lei estadual 10.181/2023). Afeta só a rede estadual (relatório 01a)."])

    r.secao("2. Como isolamos (painel escola-ano)")
    r.paragrafo("Arquivo data/processed/painel_escola_ano.parquet (src/painel.py): uma linha por escola em atividade "
                "e ano t, com histórico do ano t e desfecho em t+1. Marcações:")
    r.itens(["periodo_desfecho: 'normal', 'pandemia' (t+1 em 2020–21) ou 'regime_novo' (t+1 em 2023–24).",
             "flag_pandemia_features: as FEATURES vêm de 2020–21 (t em 2020–21). Atenção: o par 2021→2022 tem "
             "desfecho normal, mas features de pandemia.",
             "flag_regime_novo: escola da rede estadual com desfecho em 2023–24.",
             "em_V1 / em_V2 / em_V3: pertence a cada versão do experimento."])
    r.tabela(colunas_pct(vs, vs.columns[3:], vs["escola-ano"]).assign(**{"escola-ano": vs["escola-ano"].map(
             lambda v: n_pct(v, vs["escola-ano"].max()))}),
             "Tabela 1. Versões (V1 normal, V2 + regime novo, V3 completa; anos de desfecho 20xx). "
             "escola-ano: % da V3; demais: % da própria versão",
             fonte=6)

    r.secao("3. Dados do período da pandemia")
    r.figura(fig_taxas(tx), "Figura 1. Abandono (linha cheia) e reprovação (tracejada) por etapa e rede. Em 2020 "
             "ambos despencam em todas as etapas; em 2021 o abandono volta acima do nível de 2019, sobretudo no EM estadual.")
    t = tx[tx.ano.between(2018, 2022) & tx.etapa.isin(["EF-AF", "EM"]) & (tx.n >= 50)]
    t = colunas_pct(t, ["n"], t.groupby(["ano", "etapa"]).n.transform("sum"))
    r.tabela(t[["ano", "etapa", "dependencia", "n", "aprov", "reprov", "aband", "pct_esc_reprov_zero",
                "pct_esc_aband_zero"]], "Tabela 2. EF-AF e EM, 2018–2022 (n = escolas e % do total da etapa no ano; pct_esc = % de escolas com taxa zero)",
             fonte=6.5)
    r.figura(fig_zeros(tx), "Figura 2. % de escolas com reprovação zero. 2020 (pandemia) e 2023–24 estadual "
             "(regime novo) têm a mesma assinatura: a maioria das escolas não reprova ninguém.")
    r.figura(fig_matriculas(mt), "Figura 3. Matrículas públicas (índice 2019 = 100). Ajuda a separar 'menos "
             "abandono registrado' de 'menos alunos'.")
    r.tabela(td[td.ano.between(2018, 2023)], "Tabela 3. Distorção idade-série média (%), 2018–2023", fonte=7)
    r.figura(fig_persistencia(ps), "Figura 4. Correlação entre o abandono da escola em t e em t+1. Em anos "
             "normais, escolas com abandono alto tendem a continuar altas; nos pares que envolvem a pandemia, essa "
             "relação enfraquece. É o efeito direto sobre o modelo: o histórico perde poder preditivo.")
    r.tabela(colunas_pct(ps, ["n"], ps.groupby("ano_desfecho").n.transform("sum"))[
             ["par", "periodo_desfecho", "dependencia", "n", "spearman"]],
             "Tabela 4. Persistência do abandono EF-AF (Spearman), por par de anos e rede (n: % do total do par)", fonte=7)

    r.secao("4. Leitura")
    p = ps.set_index(["dependencia", "ano_desfecho"]).spearman
    r.itens([
        "2020 não mede risco: aprovação ~99% e abandono perto de zero em todas as redes e etapas, por regra "
        "(continuum, orientação de não reprovar), e não por menos risco.",
        "2021 mede, em parte, o choque: o abandono volta e passa do nível pré-pandemia no EM estadual. É risco real, "
        "mas num contexto (ensino remoto/híbrido) que não se repete.",
        f"Persistência (rede municipal, EF-AF): {p.get(('Municipal', 2019), float('nan')):.2f} em 2018→2019, "
        f"{p.get(('Municipal', 2020), float('nan')):.2f} em 2019→2020 e {p.get(('Municipal', 2021), float('nan')):.2f} "
        f"em 2020→2021. O histórico da escola é a feature mais natural do modelo e é justamente a que a pandemia distorce.",
        f"Regime novo: na rede ESTADUAL a persistência cai a {p.get(('Estadual', 2024)):.2f} em 2023→2024, "
        f"porque o rótulo mudou de regra. Na rede MUNICIPAL ela volta ao padrão ({p.get(('Municipal', 2023)):.2f} e "
        f"{p.get(('Municipal', 2024)):.2f}). Isso confirma que 2023–24 são informativos para a rede municipal "
        "(maioria do EF) e que a V2 é viável com a marcação de regime novo.",
        "Matrículas: em 2021 há um salto (EF-AF +5%, EM +11% sobre 2019) e uma queda depois. É compatível com "
        "o continuum e com matrículas mantidas sem desligamento durante o ensino remoto (hipótese). Taxas "
        "calculadas sobre essas matrículas também ficam distorcidas.",
        "Conclusão: V1 (só anos normais) é a versão principal. V2 e V3 são sensibilidades. O par 2021→2022 "
        "(features de pandemia) deve ter teste próprio: rodar V1 com e sem ele."])

    r.secao("5. Fontes")
    r.itens(["INEP: Taxas de Rendimento, TDI e Censo Escolar 2015–2024.",
             "Lei 14.040/2020; Parecer CNE/CP 11/2020; Resolução CNE/CP 2/2020 (continuum 2020–21).",
             "Portal Amazônia / O Liberal: suspensão das aulas presenciais no Pará (mar/2020), ano letivo 2021 "
             "não presencial (fev/2021) e retorno híbrido (ago/2021).",
             "Regime novo: ver relatório 01a (Revista Cenarium; SEDUC-PA IN 27/2024)."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
