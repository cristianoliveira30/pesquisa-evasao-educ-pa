"""Relatório 01a: investigação da queda do abandono em 2023–2024 (Pará).

Uso: python -m src.relatorios.r01a_abandono_2023_2024
Requer data/interim/*.parquet (src.preparar), incluindo
data/interim/aband_em_estadual_uf_2021_2024.parquet (python -m src.preparar ufs).
"""
import duckdb
import matplotlib.pyplot as plt
import pandas as pd

from src.config import DATA_INTERIM, FIGURES, ROOT, ROTULO_PRIVADA
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "01a_investigacao_abandono_2023_2024.pdf"
REND = DATA_INTERIM / "rendimento_pa.parquet"
CENSO = DATA_INTERIM / "censo_escolas_pa.parquet"
UFS = DATA_INTERIM / "aband_em_estadual_uf_2021_2024.parquet"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def dados():
    c = duckdb.connect()
    # INEP: 'Particular' (2015) e 'Privada' (2016+) -> rótulo único 'Particular/Privada'
    por_rede = c.sql(f"""
        WITH r AS (SELECT *, CASE WHEN NO_DEPENDENCIA IN ('Particular','Privada') THEN '{ROTULO_PRIVADA}' ELSE NO_DEPENDENCIA END dep FROM '{REND}')
        SELECT NU_ANO_CENSO ano, dep,
               avg(TX_ABAND_MED) aband_em, avg(TX_ABAND_FUN_AF) aband_af,
               100*avg((TX_ABAND_MED=0)::int) zero_em
        FROM r GROUP BY 1,2 ORDER BY 1""").df()
    fluxo = c.sql(f"""
        SELECT r.NU_ANO_CENSO ano, count(*) escolas, sum(c.QT_MAT_MED::INT) matriculas,
               round(avg(TX_APROV_MED),1) aprovacao, round(avg(TX_REPROV_MED),1) reprovacao,
               round(avg(TX_ABAND_MED),1) abandono
        FROM '{REND}' r JOIN '{CENSO}' c
          ON c.CO_ENTIDADE::BIGINT=r.CO_ENTIDADE AND c.NU_ANO_CENSO::INT=r.NU_ANO_CENSO
        WHERE r.NO_DEPENDENCIA='Estadual' AND TX_ABAND_MED IS NOT NULL
        GROUP BY 1 ORDER BY 1""").df()
    ufs = pd.read_parquet(UFS)
    return por_rede, fluxo, ufs


def fig_series(por_rede):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for ax, col, tit in [(axs[0], "aband_em", "Ensino Médio"), (axs[1], "aband_af", "EF Anos Finais")]:
        for dep, cor in [("Estadual", "#c0392b"), ("Municipal", "#2c7fb8"), (ROTULO_PRIVADA, "#7f7f7f"), ("Federal", "#41ab5d")]:
            d = por_rede[por_rede.dep == dep].dropna(subset=[col])
            if len(d):
                ax.plot(d.ano, d[col], marker="o", label=dep, color=cor)
        ax.axvspan(2019.5, 2021.5, color="orange", alpha=.12, label="Pandemia")
        ax.axvspan(2022.5, 2024.5, color="red", alpha=.08, label="Período investigado")
        ax.set_title(f"Taxa média de abandono: {tit} (PA)")
        ax.set_ylabel("%")
        ax.set_xticks(range(2015, 2025))
        ax.tick_params(axis="x", rotation=45)
    axs[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "01a_abandono_por_rede.png", dpi=150)
    return fig


def fig_fluxo(fluxo):
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.stackplot(fluxo.ano, fluxo.aprovacao, fluxo.reprovacao, fluxo.abandono,
                 labels=["Aprovação", "Reprovação", "Abandono"],
                 colors=["#a6d96a", "#fdae61", "#d7191c"])
    ax.set_ylim(60, 100)
    ax.set_title("Rede estadual, Ensino Médio (PA): composição média do rendimento")
    ax.set_ylabel("% (eixo a partir de 60)")
    ax.set_xticks(range(2015, 2025))
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "01a_fluxo_estadual_em.png", dpi=150)
    return fig


def fig_ufs(ufs):
    p = ufs.pivot(index="SG_UF", columns="ano", values="media")
    var = ((p[2023] - p[2022]) / p[2022] * 100).sort_values()
    fig, ax = plt.subplots(figsize=(11, 4.5))
    cores = ["#c0392b" if uf == "PA" else "#9ecae1" for uf in var.index]
    ax.bar(var.index, var.values, color=cores)
    ax.axhline(0, color="black", lw=.8)
    ax.set_title("Variação 2022→2023 do abandono médio no EM, rede estadual, por UF")
    ax.set_ylabel("variação relativa (%)")
    fig.tight_layout()
    fig.savefig(FIGURES / "01a_variacao_uf_2022_2023.png", dpi=150)
    return fig, p


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    por_rede, fluxo, ufs = dados()
    fig_u, piv = fig_ufs(ufs)
    pa = piv.loc["PA"]

    r = Relatorio(SAIDA, "Análise 1a: Investigação da queda do abandono escolar em 2023–2024 (Pará)")

    r.secao("1. Motivação")
    r.paragrafo("Na checagem inicial dos dados preparados (taxas de rendimento do INEP por escola, Pará, "
                "2015–2024), a taxa média de abandono no Ensino Médio caiu de ~8–14% para 0,7% em 2023 e "
                "1,7% em 2024. Como o desfecho do modelo é o abandono no ano t+1, essa queda afeta diretamente "
                "os rótulos. Este relatório verifica se ela é real, onde se concentra e o que implica para o desenho.")

    r.secao("2. Dados e método")
    r.itens(["Fonte: Taxas de Rendimento por escola (INEP) e Censo Escolar, 2015–2024; recorte Pará.",
             "Unidade: escola-ano. Médias simples entre escolas (não ponderadas por matrícula).",
             "Comparação externa: rede estadual, Ensino Médio, todas as UFs, 2021–2024.",
             "Harmonização: 'Particular' (2015) e 'Privada' (2016+) aparecem como 'Particular/Privada'."])

    r.secao("3. Resultados")
    r.figura(fig_series(por_rede), "Figura 1. Abandono médio por rede. A queda de 2023 ocorre na rede estadual "
             "(EM e EF-AF); a rede municipal mantém a tendência.")
    r.figura(fig_fluxo(fluxo), "Figura 2. Na rede estadual, aprovação de ~99% e reprovação de ~0,8% em "
             "2023–2024: o mesmo padrão de 2020 (pandemia).")
    t = fluxo.copy()
    t["matriculas"] = t.matriculas.map(lambda v: f"{int(v):,}".replace(",", "."))
    r.tabela(t, "Tabela 1. Rede estadual, Ensino Médio, Pará (médias entre escolas, %)")
    r.figura(fig_u, f"Figura 3. O Pará é atípico: variação de {((pa[2023]-pa[2022])/pa[2022]*100):.0f}% "
             "entre 2022 e 2023, a maior do país. PR, MT e PI também têm quedas fortes (−77% a −82%).")
    t2 = piv.loc[["PA", "AM", "AP", "MA", "MT", "TO", "RR", "AC", "RO"], [2021, 2022, 2023, 2024]].reset_index()
    t2.columns = ["UF", "2021", "2022", "2023", "2024"]
    r.tabela(t2, "Tabela 2. Abandono médio no EM, rede estadual, Amazônia Legal, %")

    r.secao("4. Achados")
    r.itens([
        "A queda não é geral: concentra-se na REDE ESTADUAL do Pará (EM: 11,6% → 0,3%; EF-AF: 3,9% → 0,3%). "
        "A rede municipal segue a tendência anterior (EF-AF 8,2% → 5,9%).",
        "Não é só abandono: a reprovação também praticamente zera (11,7% → 0,8%) e a aprovação sobe para ~99%. "
        "É a mesma assinatura de 2020, ano de aprovação/progressão quase automática na pandemia.",
        "O Pará é o caso mais extremo (−97%), mas não é isolado: todas as UFs caem de 2022 para 2023, e "
        "PR (−82%), MT (−78%) e PI (−77%) também têm quedas fortes. Isso sugere um componente nacional "
        "(pós-pandemia, políticas de permanência, mudança de registro) somado a um efeito particular do Pará. "
        "Na Amazônia Legal, só o MT (1,9%) se aproxima; as demais redes estaduais seguem bem acima "
        "(AM 4,9%; AP 8,6%; AC 14,9%).",
        "Em 2023 o número de escolas estaduais com EM sobe de 622 para 725 e as matrículas caem ~14%, "
        "o que indica também mudança de composição/registro.",
        "Hipótese (NÃO comprovada pelos dados): mudança de política ou de registro do rendimento na rede "
        "estadual do Pará (ex.: regime de progressão, normativa da SEDUC-PA ou forma de declaração no Censo). "
        "Precisa de confirmação documental (notas técnicas do INEP, normativas da SEDUC-PA)."])

    r.secao("5. Implicações para o desenho experimental (decisão revisada)")
    r.itens([
        "Rótulos de 2023–24 da rede estadual refletem, em parte, mudança de registro (progressão continuada), "
        "e não apenas menor risco de abandono.",
        "Decisão: manter 2023–24 como dados isolados e rodar DUAS versões: V1 (desfechos 2016–19 e 2022) e "
        "V2 (V1 + 2023–24, com indicador de 'regime novo'). 2020–21 fora nas duas.",
        "No Ensino Fundamental, a rede estadual é só ~10% das escolas com EF-AF; a rede municipal mantém "
        "abandono plausível em 2023–24. O impacto na V2 é localizado (ver relatório 01, seção 5).",
        "A diferença de desempenho e equidade entre V1 e V2 vira evidência de robustez para a matriz de "
        "riscos de Responsible AI (Análise 5)."])

    r.secao("6. Limitações")
    r.itens(["Médias simples entre escolas; não ponderadas por matrícula.",
             "A causa não é identificável apenas com os dados do INEP.",
             "Comparação entre UFs limitada a 2021–2024 e à rede estadual."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
