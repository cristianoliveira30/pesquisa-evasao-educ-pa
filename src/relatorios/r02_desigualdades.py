"""Relatório 02: Análise 2, desigualdades nos indicadores educacionais (Pará).

Uso: python -m src.relatorios.r02_desigualdades
Requer: data/interim/*.parquet (src.preparar, inclusive a etapa 'amazonia') e src.ibge.

Desenho:
  - Unidade: escola-ano. Etapa principal: EF Anos Finais, redes públicas (estadual + municipal).
  - Ano principal: 2019 (último ano normal antes da pandemia). Robustez: 2022 e V1 agrupada
    (bootstrap por escola, para não tratar a mesma escola em anos diferentes como independente).
  - Testes: Mann-Whitney (2 grupos) e Kruskal-Wallis (k grupos); efeito: delta de Cliff e épsilon²;
    IC 95% por bootstrap da diferença de médias; correção de Holm para comparações múltiplas.
  - Descritivo, sem inferência causal.
"""
import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

from src.config import (ANOS_DESFECHO, DATA_INTERIM, FIGURES, ROOT, ROTULO_PRIVADA, SEED, TABLES)
from src.relatorios.formato import colunas_pct, milhar, n_pct
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "02_desigualdades.pdf"
I = DATA_INTERIM
V1 = ANOS_DESFECHO["V1_normal"]
ANO = 2019
RNG = np.random.default_rng(SEED)
B = 1000  # réplicas bootstrap
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
IND = {"aband": "Abandono", "reprov": "Reprovação", "aprov": "Aprovação", "tdi": "Distorção idade-série"}


# =================================================================== base
def base() -> pd.DataFrame:
    df = duckdb.connect().sql(f"""
      WITH c AS (
        SELECT NU_ANO_CENSO::INT ano, CO_ENTIDADE::BIGINT escola, CO_MUNICIPIO::BIGINT mun,
          CASE TP_DEPENDENCIA WHEN '1' THEN 'Federal' WHEN '2' THEN 'Estadual'
               WHEN '3' THEN 'Municipal' WHEN '4' THEN '{ROTULO_PRIVADA}' END rede,
          CASE TP_LOCALIZACAO WHEN '1' THEN 'Urbana' WHEN '2' THEN 'Rural' END loc,
          CASE TP_LOCALIZACAO_DIFERENCIADA WHEN '2' THEN 'Terra indígena' WHEN '5' THEN 'Terra indígena'
               WHEN '3' THEN 'Quilombola' WHEN '6' THEN 'Quilombola' WHEN '1' THEN 'Assentamento'
               WHEN '8' THEN 'Comunidade tradicional (2023+)'
               WHEN '0' THEN 'Nenhuma' WHEN '4' THEN 'Nenhuma' ELSE 'Não informado' END loc_dif,
          TRY_CAST(QT_MAT_FUND_AF AS INT) mat_af
        FROM '{I / "censo_escolas_pa.parquet"}' WHERE TP_SITUACAO_FUNCIONAMENTO='1')
      SELECT c.*, r.TX_ABAND_FUN_AF aband, r.TX_REPROV_FUN_AF reprov, r.TX_APROV_FUN_AF aprov,
             d.TDI_FUN_AF tdi, i.ideb, i.nota_saeb_media nota_saeb, s.INSE_VALOR inse,
             b.vuln_mun
      FROM c JOIN '{I / "rendimento_pa.parquet"}' r ON r.CO_ENTIDADE=c.escola AND r.NU_ANO_CENSO=c.ano
      LEFT JOIN '{I / "distorcao_pa.parquet"}' d ON d.CO_ENTIDADE=c.escola AND d.NU_ANO_CENSO=c.ano
      LEFT JOIN '{I / "ideb_pa.parquet"}' i ON i.CO_ENTIDADE=c.escola AND i.ano=c.ano AND i.etapa='EF-AF'
      LEFT JOIN '{I / "inse_pa.parquet"}' s ON s.CO_ENTIDADE=c.escola AND s.NU_ANO_SAEB=c.ano
      LEFT JOIN '{I / "ibge_municipios_pa.parquet"}' b ON b.CO_MUNICIPIO=c.mun
      WHERE r.TX_ABAND_FUN_AF IS NOT NULL""").df()
    # vuln_mun: tercis do índice municipal do IBGE (src/ibge.py). Descreve o MUNICÍPIO, não a escola.
    df["porte"] = pd.cut(df.mat_af, [0, 19, 49, 99, 1e9], labels=["<20", "20–49", "50–99", "100+"]).astype(str)
    df["mat_af"] = df.mat_af.fillna(0)
    return df


# =================================================================== estatística
def cliff(a, b):
    u = stats.mannwhitneyu(a, b, alternative="two-sided")
    return 2 * u.statistic / (len(a) * len(b)) - 1, u.pvalue


def boot_diff(d, col, g, ga, gb, cluster="escola"):
    """IC 95% da diferença de médias (ga − gb), reamostrando ESCOLAS (cluster) dentro de cada grupo."""
    out = []
    grupos = {k: v.groupby(cluster)[col].agg(["sum", "count"]) for k, v in d.groupby(g)}
    A, Bb = grupos[ga].values, grupos[gb].values
    for _ in range(B):
        a = A[RNG.integers(0, len(A), len(A))].sum(0)
        b = Bb[RNG.integers(0, len(Bb), len(Bb))].sum(0)
        out.append(a[0] / a[1] - b[0] / b[1])
    return np.percentile(out, [2.5, 97.5])


def comparar(d, g, ga, gb, col, rotulo, recorte):
    d = d.dropna(subset=[col])
    a, b = d.loc[d[g] == ga, col], d.loc[d[g] == gb, col]
    if len(a) < 10 or len(b) < 10:
        return None
    delta, p = cliff(a.values, b.values)
    lo, hi = boot_diff(d[d[g].isin([ga, gb])], col, g, ga, gb)
    wa = np.average(a, weights=d.loc[a.index, "mat_af"].clip(lower=1))
    wb = np.average(b, weights=d.loc[b.index, "mat_af"].clip(lower=1))
    return dict(recorte=recorte, dimensao=rotulo, indicador=IND.get(col, col), grupo_a=ga, grupo_b=gb,
                n_a=len(a), n_b=len(b), media_a=a.mean(), media_b=b.mean(), mediana_a=a.median(),
                mediana_b=b.median(), pond_a=wa, pond_b=wb, diff=a.mean() - b.mean(), ic_lo=lo, ic_hi=hi,
                cliff=delta, p=p)


def kruskal(d, g, col, ordem):
    d = d.dropna(subset=[col])
    amostras = [d.loc[d[g] == k, col].values for k in ordem if (d[g] == k).sum() >= 10]
    h, p = stats.kruskal(*amostras)
    n = sum(map(len, amostras))
    return h, p, h / (n - 1)  # épsilon²


def mag(delta):  # Romano et al. (2006)
    a = abs(delta)
    return "desprezível" if a < .147 else "pequeno" if a < .33 else "médio" if a < .474 else "grande"


COMPARACOES = [  # (coluna de grupo, grupo A, grupo B, rótulo)
    ("loc", "Rural", "Urbana", "Localização"),
    ("loc_dif", "Terra indígena", "Nenhuma", "Loc. diferenciada"),
    ("loc_dif", "Quilombola", "Nenhuma", "Loc. diferenciada"),
    ("loc_dif", "Assentamento", "Nenhuma", "Loc. diferenciada"),
    ("rede", "Municipal", "Estadual", "Rede"),
    ("vuln_mun", "T3 maior vuln.", "T1 menor vuln.", "Contexto municipal (IBGE)"),
]


def bateria(df):
    linhas = []
    recortes = {f"{ANO}": df[df.ano == ANO], "2022": df[df.ano == 2022],
                "V1 agrupada": df[df.ano.isin(V1)]}
    for rec, d in recortes.items():
        d = d[d.rede.isin(["Estadual", "Municipal"])]
        for g, ga, gb, rot in COMPARACOES:
            for col in IND:
                x = comparar(d, g, ga, gb, col, rot, rec)
                if x:
                    linhas.append(x)
    t = pd.DataFrame(linhas)
    t["p_holm"] = multipletests(t.p, method="holm")[1]
    t["efeito"] = t.cliff.map(mag)
    return t


def inse_faixas(df):
    """INSE em tercis (escolas com INSE, 2019): só o subconjunto coberto."""
    d = df[(df.ano == ANO) & df.inse.notna() & df.rede.isin(["Estadual", "Municipal"])].copy()
    d["inse_t"] = pd.qcut(d.inse, 3, labels=["T1 menor INSE", "T2", "T3 maior INSE"]).astype(str)
    linhas = []
    for col in IND:
        h, p, e2 = kruskal(d, "inse_t", col, ["T1 menor INSE", "T2", "T3 maior INSE"])
        x = comparar(d, "inse_t", "T1 menor INSE", "T3 maior INSE", col, "INSE (subconjunto)", f"{ANO}")
        linhas.append({**x, "H": h, "p_kw": p, "eps2": e2})
    return d, pd.DataFrame(linhas)


def kruskal_tabela(df):
    d = df[(df.ano == ANO) & df.rede.isin(["Estadual", "Municipal"])]
    linhas = []
    for g, ordem, rot in [("loc_dif", ["Nenhuma", "Assentamento", "Quilombola", "Terra indígena"], "Loc. diferenciada"),
                          ("vuln_mun", ["T1 menor vuln.", "T2", "T3 maior vuln."], "Contexto municipal (IBGE)"),
                          ("porte", ["<20", "20–49", "50–99", "100+"], "Porte (matr. EF-AF)")]:
        for col in IND:
            h, p, e2 = kruskal(d, g, col, ordem)
            linhas.append([rot, IND[col], round(h, 1), p, round(e2, 3)])
    t = pd.DataFrame(linhas, columns=["dimensão", "indicador", "H", "p", "épsilon²"])
    t["p_holm"] = multipletests(t.p, method="holm")[1]
    return t


def estratificado(df):
    """Rural × urbana dentro de rede × porte: o efeito se mantém sem confusão por rede/porte?"""
    d = df[df.ano.isin(V1) & df.rede.isin(["Estadual", "Municipal"])]
    linhas = []
    for (rede, porte), s in d.groupby(["rede", "porte"]):
        a, b = s.loc[s["loc"] == "Rural", "aband"], s.loc[s["loc"] == "Urbana", "aband"]
        if len(a) >= 20 and len(b) >= 20:
            delta, p = cliff(a.values, b.values)
            linhas.append([rede, porte, len(a), len(b), round(a.mean(), 1), round(b.mean(), 1), round(delta, 2), mag(delta)])
    return pd.DataFrame(linhas, columns=["rede", "porte", "n rural", "n urbana", "média rural", "média urbana",
                                         "Cliff δ", "efeito"])


def amazonia():
    return duckdb.connect().sql(f"""
        SELECT NU_ANO_CENSO ano, SG_UF uf, count(TX_ABAND_FUN_AF) n,
               avg(TX_ABAND_FUN_AF) aband_af, avg(TX_REPROV_FUN_AF) reprov_af, avg(TX_ABAND_MED) aband_em
        FROM '{I / "rendimento_amazonia_legal.parquet"}'
        WHERE NO_DEPENDENCIA IN ('Estadual','Municipal') GROUP BY 1,2 ORDER BY 2,1""").df()


def amazonia_teste():
    """PA × demais UFs da AL, escola a escola, EF-AF, 2019 e 2022."""
    d = duckdb.connect().sql(f"""SELECT NU_ANO_CENSO ano, SG_UF='PA' pa, TX_ABAND_FUN_AF aband
        FROM '{I / "rendimento_amazonia_legal.parquet"}'
        WHERE NO_DEPENDENCIA IN ('Estadual','Municipal') AND TX_ABAND_FUN_AF IS NOT NULL
          AND NU_ANO_CENSO IN (2019, 2022)""").df()
    linhas = []
    for ano, s in d.groupby("ano"):
        a, b = s.loc[s.pa, "aband"], s.loc[~s.pa, "aband"]
        delta, p = cliff(a.values, b.values)
        linhas.append([ano, len(a), len(b), round(a.mean(), 1), round(b.mean(), 1), round(delta, 2), mag(delta), p])
    return pd.DataFrame(linhas, columns=["ano", "n PA", "n demais AL", "média PA", "média demais AL",
                                         "Cliff δ", "efeito", "p"])


# =================================================================== figuras
def sombra(ax):
    ax.axvspan(2019.5, 2021.5, color="orange", alpha=.12)
    ax.axvspan(2022.5, 2024.5, color="red", alpha=.06)


def fig_tendencias(df):
    d = df[df.rede.isin(["Estadual", "Municipal"])]
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.8), sharey=True)
    for ax, (g, ordem, tit) in zip(axs, [
            ("loc", ["Urbana", "Rural"], "Localização"),
            ("loc_dif", ["Nenhuma", "Assentamento", "Quilombola", "Terra indígena"], "Localização diferenciada"),
            ("vuln_mun", ["T1 menor vuln.", "T2", "T3 maior vuln."], "Contexto municipal (IBGE)")]):
        for k in ordem:
            s = d[d[g] == k].groupby("ano").aband.agg(["mean", "count"])
            ax.plot(s.index, s["mean"], marker="o", ms=3, label=f"{k} (n̄={s['count'].mean():.0f})")
        sombra(ax)
        ax.set_title(tit, fontsize=10)
        ax.set_xticks(range(2015, 2025, 2))
        ax.legend(fontsize=6.5)
    axs[0].set_ylabel("abandono EF-AF médio (%)")
    fig.tight_layout()
    fig.savefig(FIGURES / "02_tendencias.png", dpi=150)
    return fig


def fig_boxplots(df):
    d = df[(df.ano == ANO) & df.rede.isin(["Estadual", "Municipal"])]
    fig, axs = plt.subplots(1, 4, figsize=(11, 4), sharey=True)
    for ax, (g, ordem, tit) in zip(axs, [
            ("loc", ["Urbana", "Rural"], "Localização"),
            ("loc_dif", ["Nenhuma", "Assentamento", "Quilombola", "Terra indígena"], "Loc. diferenciada"),
            ("rede", ["Estadual", "Municipal"], "Rede"),
            ("vuln_mun", ["T1 menor vuln.", "T2", "T3 maior vuln."], "Contexto mun. (IBGE)")]):
        vals = [d.loc[d[g] == k, "aband"].values for k in ordem]
        ax.boxplot(vals, showfliers=False, widths=.6)
        ax.scatter([i + 1 for i in range(len(vals))], [v.mean() for v in vals], marker="D", color="#c0392b",
                   zorder=3, s=18, label="média")
        tot = sum(map(len, vals))
        ax.set_xticks(range(1, len(ordem) + 1),
                      [f"{k}\n{n_pct(len(v), tot, 0)}" for k, v in zip(ordem, vals)], fontsize=6.5, rotation=20)
        ax.set_title(tit, fontsize=10)
    axs[0].set_ylabel(f"abandono EF-AF, {ANO} (%)")
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "02_boxplots_2019.png", dpi=150)
    return fig


def fig_forest(t):
    d = t[t.indicador == "Abandono"].copy()
    d["rot"] = d.grupo_a + " − " + d.grupo_b
    rots = list(dict.fromkeys(d.rot))
    fig, ax = plt.subplots(figsize=(11, 4.2))
    for k, (rec, cor) in enumerate([(f"{ANO}", "#2c7fb8"), ("2022", "#41ab5d"), ("V1 agrupada", "#636363")]):
        s = d[d.recorte == rec].set_index("rot").reindex(rots)
        y = np.arange(len(rots)) + (k - 1) * .22
        ax.errorbar(s["diff"], y, xerr=[s["diff"] - s.ic_lo, s.ic_hi - s["diff"]], fmt="o", color=cor,
                    capsize=3, label=rec)
    ax.axvline(0, color="black", lw=.8)
    ax.set_yticks(range(len(rots)), rots, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("diferença de médias do abandono EF-AF (pontos percentuais), IC 95% bootstrap por escola")
    ax.set_title("Diferenças entre grupos (A − B): positivo = grupo A com mais abandono")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURES / "02_forest_abandono.png", dpi=150)
    return fig


def fig_inse(d):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.6))
    ordem = ["T1 menor INSE", "T2", "T3 maior INSE"]
    for ax, col in zip(axs, ["aband", "tdi"]):
        vals = [d.loc[d.inse_t == k, col].dropna().values for k in ordem]
        ax.boxplot(vals, showfliers=False)
        ax.set_xticks([1, 2, 3], [f"{k}\nn={len(v)}" for k, v in zip(ordem, vals)], fontsize=8)
        ax.set_title(f"{IND[col]} EF-AF por tercil de INSE ({ANO})", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "02_inse.png", dpi=150)
    return fig


def fig_amazonia(am):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.9))
    for uf, s in am.groupby("uf"):
        destaque = uf == "PA"
        axs[0].plot(s.ano, s.aband_af, marker="o" if destaque else None, lw=2.5 if destaque else 1,
                    color="#c0392b" if destaque else "#9e9e9e", alpha=1 if destaque else .7, zorder=3 if destaque else 1)
        axs[0].annotate(uf, (s.ano.iloc[-1], s.aband_af.iloc[-1]), fontsize=7, xytext=(3, 0),
                        textcoords="offset points", color="#c0392b" if destaque else "#616161")
    sombra(axs[0])
    axs[0].set_title("Abandono EF-AF médio por UF (Amazônia Legal)", fontsize=10)
    axs[0].set_xticks(range(2015, 2025, 2))
    axs[0].set_ylabel("%")
    s = am[am.ano == ANO].sort_values("aband_af", ascending=False)
    axs[1].bar(s.uf, s.aband_af, color=["#c0392b" if u == "PA" else "#9ecae1" for u in s.uf])
    tot = s.n.sum()
    for x, (v, n) in enumerate(zip(s.aband_af, s.n)):
        axs[1].text(x, v + .2, f"{v:.1f}\n{n_pct(n, tot, 0)}", ha="center", fontsize=6)
    axs[1].set_title(f"{ANO}: média e nº de escolas (% do total AL)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGURES / "02_amazonia_legal.png", dpi=150)
    return fig


# =================================================================== relatório
CURTO = {"Rural−Urbana": "Rur−Urb", "Terra indígena−Nenhuma": "Indíg−Nenh", "Quilombola−Nenhuma": "Quil−Nenh",
         "Assentamento−Nenhuma": "Assent−Nenh", "Municipal−Estadual": "Mun−Est",
         "T3 maior vuln.−T1 menor vuln.": "VulnT3−T1"}


def tab_comp(t, rec):
    d = t[(t.recorte == rec)].copy()
    out = pd.DataFrame({
        "A − B": (d.grupo_a + "−" + d.grupo_b).map(lambda x: CURTO.get(x, x)),
        "ind.": d.indicador.map({"Abandono": "Aband.", "Reprovação": "Reprov.", "Aprovação": "Aprov.",
                                 "Distorção idade-série": "TDI"}),
        "n A": [n_pct(a, a + b, 0) for a, b in zip(d.n_a, d.n_b)],
        "n B": [n_pct(b, a + b, 0) for a, b in zip(d.n_a, d.n_b)],
        "média A": d.media_a.round(1), "média B": d.media_b.round(1),
        "pond. A": d.pond_a.round(1), "pond. B": d.pond_b.round(1),
        "dif.": d["diff"].map(lambda x: f"{x:+.1f}"),
        "IC95": [f"[{l:+.1f};{h:+.1f}]" for l, h in zip(d.ic_lo, d.ic_hi)],
        "δ": d.cliff.round(2), "efeito": d.efeito.str[:5],
        "p Holm": d.p_holm.map(lambda p: "<0,001" if p < .001 else f"{p:.3f}".replace(".", ","))})
    return out


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    df = base()
    t = bateria(df)
    t.to_csv(TABLES / "02_comparacoes.csv", index=False)
    kt = kruskal_tabela(df)
    kt.to_csv(TABLES / "02_kruskal.csv", index=False)
    d_inse, ti = inse_faixas(df)
    ti.to_csv(TABLES / "02_inse.csv", index=False)
    est = estratificado(df)
    est.to_csv(TABLES / "02_rural_urbana_estratificado.csv", index=False)
    am, at = amazonia(), amazonia_teste()
    am.to_csv(TABLES / "02_amazonia_legal.csv", index=False)

    a19 = t[(t.recorte == f"{ANO}") & (t.indicador == "Abandono")].set_index(["grupo_a", "grupo_b"])
    g = lambda a, b, c="diff": a19.loc[(a, b), c]
    r = Relatorio(SAIDA, "Análise 2: Desigualdades nos indicadores educacionais (Pará)")
    r.secao("Objetivo e desenho")
    r.paragrafo("Investigar diferenças nos indicadores educacionais entre grupos de escolas e contextos territoriais. "
                "Unidade: escola-ano. Etapa: EF Anos Finais (a etapa-alvo; o EM é quase todo estadual, ver Análise 1). "
                "Redes públicas (estadual e municipal). Indicadores: abandono, reprovação, aprovação e distorção "
                "idade-série; IDEB e INSE onde existem.")
    r.itens([f"Ano principal: {ANO}, o último ano normal antes da pandemia e com INSE/IDEB. Robustez: 2022 "
             "(primeiro ano normal após a pandemia) e V1 agrupada (2016–19 e 2022).",
             "Testes: Mann-Whitney (2 grupos) e Kruskal-Wallis (k grupos), adequados a taxas assimétricas e com "
             "muitos zeros. Efeito: delta de Cliff (|δ| < 0,147 desprezível; < 0,33 pequeno; < 0,474 médio; "
             "≥ 0,474 grande) e épsilon². IC 95% da diferença de médias por bootstrap reamostrando escolas "
             f"({B} réplicas). p-valores corrigidos por Holm.",
             "Médias simples entre escolas (cada escola pesa 1) e ponderadas por matrícula EF-AF ('pond.'), que "
             "aproximam a taxa vista pelo aluno.",
             "Contexto municipal (IBGE): tercis de um índice de vulnerabilidade do município (média de z-scores de "
             "−alfabetização, −log PIB per capita e % rural). Descreve o MUNICÍPIO, não a escola; usado porque o "
             "INSE cobre só ~25% das escolas municipais rurais (Análise 1)."])

    r.secao("Principais disparidades")
    r.itens([
        f"Rural × urbana: escolas rurais têm abandono EF-AF {g('Rural', 'Urbana'):+.1f} p.p. maior em {ANO} "
        f"(Cliff δ = {g('Rural', 'Urbana', 'cliff'):.2f}, {mag(g('Rural', 'Urbana', 'cliff'))}).",
        f"Terra indígena × demais: {g('Terra indígena', 'Nenhuma'):+.1f} p.p. de abandono "
        f"(δ = {g('Terra indígena', 'Nenhuma', 'cliff'):.2f}: média maior puxada por poucas escolas de abandono muito alto, "
        "mas mediana menor; ver Figura 2). Quilombola × demais: {g('Quilombola', 'Nenhuma'):+.1f} p.p.",
        f"Municipal × estadual: {g('Municipal', 'Estadual'):+.1f} p.p. de abandono (δ = {g('Municipal', 'Estadual', 'cliff'):.2f}).",
        f"Contexto municipal: escolas de municípios mais vulneráveis (T3) têm {g('T3 maior vuln.', 'T1 menor vuln.'):+.1f} p.p. "
        f"de abandono em relação ao T1 (δ = {g('T3 maior vuln.', 'T1 menor vuln.', 'cliff'):.2f}).",
        "As mesmas direções aparecem em 2022 e na V1 agrupada (Figura 3), o que indica disparidades estruturais e "
        "não de um ano específico.",
        "Grupos se sobrepõem (rural ≈ municipal ≈ pequena ≈ município vulnerável): a seção 6 mostra quanto da "
        "diferença rural × urbana resiste quando se compara dentro da mesma rede e porte."])

    r.secao("1. Evolução no tempo")
    r.figura(fig_tendencias(df), "Figura 1. Abandono EF-AF médio por grupo, 2015–2024 (n̄ = nº médio de escolas por "
             "ano). Faixas: pandemia (laranja) e regime novo da rede estadual (vermelho).")

    r.secao(f"2. Distribuições em {ANO}")
    r.figura(fig_boxplots(df), f"Figura 2. Abandono EF-AF por grupo em {ANO} (caixa = quartis; losango = média; "
             "rótulos = n e % do total). As distribuições são assimétricas: a média fica acima da mediana.")

    r.secao("3. Comparações entre pares de grupos")
    r.figura(fig_forest(t), "Figura 3. Diferença de médias do abandono (A − B) com IC 95% bootstrap, em três recortes.")
    r.tabela(tab_comp(t, f"{ANO}"), f"Tabela 1. Comparações em {ANO}, quatro indicadores (n: % do par; pond.: média "
             "ponderada por matrícula)", fonte=5.2)
    r.paragrafo("Tabelas completas (2022 e V1 agrupada): reports/tables/02_comparacoes.csv.")

    r.secao("4. Testes com mais de dois grupos (Kruskal-Wallis)")
    kt2 = kt.copy()
    kt2["p Holm"] = kt2.p_holm.map(lambda p: "<0,001" if p < .001 else f"{p:.3f}")
    r.tabela(kt2[["dimensão", "indicador", "H", "épsilon²", "p Holm"]], f"Tabela 2. Kruskal-Wallis, {ANO}", fonte=7)
    r.paragrafo("Épsilon² indica a fração da variação de postos explicada pelo grupo. Valores baixos (< 0,04) com p "
                "significativo significam diferenças reais, mas pequenas diante da grande variação entre escolas.")

    r.secao("5. Vulnerabilidade: INSE (subconjunto) e contexto municipal (IBGE)")
    r.figura(fig_inse(d_inse), f"Figura 4. Abandono e distorção por tercil de INSE ({ANO}). Apenas escolas com INSE "
             f"({milhar(len(d_inse))} de {milhar(((df.ano == ANO) & df.rede.isin(['Estadual', 'Municipal'])).sum())} "
             "com abandono EF-AF).")
    ti2 = ti.assign(**{"dif. [IC95]": [f"{x:+.1f} [{l:+.1f}; {h:+.1f}]" for x, l, h in zip(ti["diff"], ti.ic_lo, ti.ic_hi)],
                       "Cliff δ": ti.cliff.round(2), "épsilon²": ti.eps2.round(3)})
    r.tabela(ti2[["indicador", "n_a", "n_b", "dif. [IC95]", "Cliff δ", "épsilon²"]].rename(
        columns={"n_a": "n T1", "n_b": "n T3"}), "Tabela 3. INSE: T1 (menor) − T3 (maior)", fonte=7)
    r.itens(["O INSE separa bem a distorção idade-série e o abandono no subconjunto coberto.",
             "Limite: o subconjunto exclui ~3/4 das escolas municipais rurais, justamente as de maior abandono. "
             "A diferença real entre os mais e os menos vulneráveis tende a ser MAIOR que a medida aqui.",
             "O contexto municipal (IBGE) cobre todas as escolas e aponta na mesma direção (Tabela 1, Figura 3)."])

    r.secao("6. Sobreposição de grupos: rural × urbana dentro de rede e porte")
    r.tabela(est, "Tabela 4. Abandono EF-AF rural × urbana por rede × porte (V1 agrupada)", fonte=7)
    r.paragrafo("Se o efeito rural × urbana encolhe dentro dos estratos, parte da diferença geral vem da composição "
                "(escolas rurais são mais municipais e menores). O que sobra dentro dos estratos é a parte 'territorial' "
                "da disparidade. Ainda assim, não é causal: outras variáveis (distância, transporte, oferta) não foram controladas.")

    r.secao("7. Pará × demais estados da Amazônia Legal")
    r.figura(fig_amazonia(am), "Figura 5. Abandono EF-AF médio (redes públicas) por UF da Amazônia Legal. O MA entra "
             "inteiro (só parte do estado está na AL).")
    r.tabela(at.assign(p=at.p.map(lambda p: "<0,001" if p < .001 else f"{p:.3f}"),
                       **{"n PA": at["n PA"].map(milhar), "n demais AL": at["n demais AL"].map(milhar)}),
             "Tabela 5. Pará × demais UFs da Amazônia Legal, escola a escola (EF-AF)", fonte=7)
    pa = am[(am.uf == "PA") & (am.ano == ANO)].aband_af.iloc[0]
    rank = (am[am.ano == ANO].sort_values("aband_af", ascending=False).uf.tolist().index("PA") + 1)
    r.paragrafo(f"Em {ANO} o Pará tem abandono EF-AF médio de {pa:.1f}%, o {rank}º maior entre as 9 UFs da Amazônia "
                "Legal. As definições do indicador são as mesmas em todas as UFs (INEP), mas regras de progressão "
                "e registro variam por rede. Em 2023–24 o PA cai mais que os demais (regime novo estadual).")

    r.secao("8. Limites de interpretação")
    r.itens(["Associação, não causalidade: nenhum grupo 'causa' abandono; os grupos marcam contextos com "
             "diferenças de oferta, distância, renda, infraestrutura e registro.",
             "Unidade escola-ano: os resultados descrevem ESCOLAS, não estudantes. Médias ponderadas por matrícula "
             "estão nas tabelas, mas não substituem dados individuais.",
             "Taxas de escolas pequenas são instáveis (Análise 1, seção 8). Os testes de postos são robustos a "
             "valores extremos, mas não ao ruído de escolas com poucos alunos.",
             "Grupos pequenos (quilombola, terra indígena) têm IC largos; comunidade tradicional só existe a partir de 2023.",
             "INSE e IDEB só cobrem o subconjunto avaliado pelo SAEB (viés de seleção para escolas maiores e urbanas)."])

    r.secao("9. Implicações para a modelagem (Análise 3)")
    r.itens(["As disparidades de base são grandes. Um modelo bem calibrado vai prever mais risco para escolas "
             "rurais, indígenas e de municípios vulneráveis. A pergunta de fairness é se ERRA de forma diferente "
             "entre esses grupos (falsos negativos, falsos positivos), não se prevê taxas diferentes.",
             "Demographic parity tende a ser 'violada' por construção, dado o desfecho desigual. Equal opportunity e "
             "equalized odds são as métricas mais informativas aqui.",
             "Grupos de fairness confirmados: rural × urbana; indígena; quilombola; estadual × municipal; tercis de "
             "contexto municipal (IBGE); INSE apenas no subconjunto."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
