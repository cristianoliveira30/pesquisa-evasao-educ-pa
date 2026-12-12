"""Relatório 01: Análise 1, auditoria e qualidade dos dados (Pará, 2015–2024).

Uso: python -m src.relatorios.r01_qualidade_dados
Requer: src.preparar (censo, rendimento, distorcao, inse) e src.ibge.
Saídas: reports/pdf/01_qualidade_dados.pdf, reports/figures/01_*.png, reports/tables/01_*.csv

Duas versões do experimento (src/config.py: ANOS_DESFECHO):
  V1 = sem 2023–24 como desfecho; V2 = com 2023–24 (sinalizados como regime novo).
"""
import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import ANOS_DESFECHO, DATA_INTERIM, FIGURES, ROOT, ROTULO_PRIVADA, TABLES
from src.relatorios.formato import colunas_pct, milhar, n_pct
from src.relatorios.pdf import Relatorio

SAIDA = ROOT / "reports" / "pdf" / "01_qualidade_dados.pdf"
I = DATA_INTERIM
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
V1, V2 = ANOS_DESFECHO["V1_normal"], ANOS_DESFECHO["V2_com_regime_novo"]
CORES_REDE = {"Estadual": "#c0392b", "Municipal": "#2c7fb8", ROTULO_PRIVADA: "#7f7f7f", "Federal": "#41ab5d"}
RACAS = ["BRANCA", "PRETA", "PARDA", "AMARELA", "INDIGENA"]

con = duckdb.connect()
con.cursor().execute(f"""
CREATE VIEW censo AS SELECT
  NU_ANO_CENSO::INT ano, CO_ENTIDADE::BIGINT escola, CO_MUNICIPIO::BIGINT municipio,
  TP_SITUACAO_FUNCIONAMENTO::INT situacao,
  CASE TP_DEPENDENCIA WHEN '1' THEN 'Federal' WHEN '2' THEN 'Estadual'
                      WHEN '3' THEN 'Municipal' WHEN '4' THEN '{ROTULO_PRIVADA}' END dependencia,
  CASE TP_LOCALIZACAO WHEN '1' THEN 'Urbana' WHEN '2' THEN 'Rural' END localizacao,
  -- Harmonização 2012–2018 -> 2019+: 4 (uso sustentável) -> 0; 5 -> 2 (TI); 6 -> 3 (quilombo)
  CASE TP_LOCALIZACAO_DIFERENCIADA WHEN '2' THEN 'Terra indígena' WHEN '5' THEN 'Terra indígena'
       WHEN '3' THEN 'Quilombola' WHEN '6' THEN 'Quilombola' WHEN '1' THEN 'Assentamento' WHEN '8' THEN 'Comunidade tradicional (2023+)'
       WHEN '0' THEN 'Nenhuma' WHEN '4' THEN 'Nenhuma' ELSE 'Não informado' END loc_diferenciada,
  TRY_CAST(QT_MAT_BAS AS INT) mat, TRY_CAST(QT_MAT_FUND_AF AS INT) mat_af, TRY_CAST(QT_MAT_MED AS INT) mat_med,
  TRY_CAST(QT_MAT_BAS_ND AS INT) mat_raca_nd,
  {", ".join(f"TRY_CAST(QT_MAT_BAS_{r} AS INT) mat_{r.lower()}" for r in RACAS)},
  *
FROM '{I / "censo_escolas_pa.parquet"}';
CREATE VIEW rend AS SELECT NU_ANO_CENSO ano, CO_ENTIDADE escola,
  replace(NO_DEPENDENCIA, 'Particular', 'Privada') dep_rend, * FROM '{I / "rendimento_pa.parquet"}';
CREATE VIEW inse AS SELECT * FROM '{I / "inse_pa.parquet"}';
CREATE VIEW ideb AS SELECT * FROM '{I / "ideb_pa.parquet"}';
CREATE VIEW ibge AS SELECT * FROM '{I / "ibge_municipios_pa.parquet"}';
""")
sql = lambda s: con.cursor().sql(s).df()
one = lambda s: con.cursor().execute(s).fetchone()
lista = lambda anos: ",".join(map(str, anos))


def salvar_tab(df, nome):
    TABLES.mkdir(parents=True, exist_ok=True)
    df.to_csv(TABLES / f"01_{nome}.csv", index=False)
    return df


def fig_salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(FIGURES / f"01_{nome}.png", dpi=150)
    return fig


def fmt(df):
    """Milhar com ponto (exceto colunas de ano)."""
    out = df.copy()
    for c in out.columns:
        if str(c) != "ano":
            out[c] = out[c].map(lambda v: f"{v:,.0f}".replace(",", ".")
                                if isinstance(v, (int, np.integer)) else v)
    return out


# =================================================================== cálculos
def inventario():
    linhas = []
    for nome, arq, unidade, anos in [
        ("Censo Escolar (escolas)", "censo_escolas_pa.parquet", "escola-ano", "2015–2024"),
        ("Taxas de rendimento", "rendimento_pa.parquet", "escola-ano", "2015–2024"),
        ("Distorção idade-série", "distorcao_pa.parquet", "escola-ano", "2015–2024"),
        ("INSE (SAEB)", "inse_pa.parquet", "escola-edição", "2019, 2021, 2023"),
        ("IDEB (por escola)", "ideb_pa.parquet", "escola-etapa-edição", "2015–2025 (ímpares)"),
        ("IBGE (Censo 2022 + PIB)", "ibge_municipios_pa.parquet", "município", "2022 (PIB 2015–2023)")]:
        n, k = one(f"SELECT count(*), (SELECT count(*) FROM (DESCRIBE SELECT * FROM '{I/arq}')) FROM '{I/arq}'")
        linhas.append([nome, unidade, anos, f"{n:,}".replace(",", "."), k])
    return salvar_tab(pd.DataFrame(linhas, columns=["Base", "Unidade", "Anos", "Linhas", "Colunas"]), "inventario")


def cobertura():
    return salvar_tab(sql("""
        SELECT c.ano, count(*) cadastradas, count(*) FILTER (situacao=1) em_atividade,
               count(r.escola) com_rendimento,
               count(r.TX_ABAND_FUN_AF) com_aband_af, count(r.TX_ABAND_MED) com_aband_em,
               count(i.CO_ENTIDADE) com_inse
        FROM censo c LEFT JOIN rend r USING (ano, escola)
        LEFT JOIN inse i ON i.CO_ENTIDADE=c.escola AND i.NU_ANO_SAEB=c.ano
        GROUP BY 1 ORDER BY 1"""), "cobertura")


def esquema():
    cols = [r[0] for r in con.cursor().execute(f"DESCRIBE SELECT * FROM '{I/'censo_escolas_pa.parquet'}'").fetchall()]
    expr = ", ".join(f'count("{c}") > 0 AS "{c}"' for c in cols)
    pres = sql(f"SELECT NU_ANO_CENSO::INT ano, {expr} FROM '{I/'censo_escolas_pa.parquet'}' GROUP BY 1 ORDER BY 1").set_index("ano")
    todos = pres.all()
    resumo = pd.DataFrame({"ano": pres.index, "colunas": pres.sum(axis=1).values})
    return salvar_tab(resumo, "colunas_por_ano"), len(cols), int(todos.sum()), int((~todos).sum())


VARS_FEATURES = ["IN_AGUA_POTAVEL", "IN_ENERGIA_REDE_PUBLICA", "IN_ESGOTO_REDE_PUBLICA", "IN_BANHEIRO",
                 "IN_BIBLIOTECA", "IN_LABORATORIO_INFORMATICA", "IN_INTERNET", "IN_BANDA_LARGA",
                 "IN_QUADRA_ESPORTES", "IN_ALIMENTACAO", "QT_SALAS_UTILIZADAS", "QT_DOC_BAS", "QT_TUR_BAS",
                 "QT_MAT_BAS", "QT_TRANSP_PUBLICO", "QT_PROF_PSICOLOGO", "IN_EDUCACAO_INDIGENA",
                 "TP_LOCALIZACAO_DIFERENCIADA"]


def ausentes():
    expr = ", ".join(f'round(100 - 100.0*count("{v}")/count(*), 1) "{v}"' for v in VARS_FEATURES)
    return sql(f"SELECT ano, {expr} FROM censo WHERE situacao=1 GROUP BY 1 ORDER BY 1").set_index("ano")


def grupos():
    """escola-ano com desfecho em t+1 (features em t), nas duas versões."""
    out = {}
    for col in ["localizacao", "dependencia", "loc_diferenciada"]:
        partes = []
        for nome, anos in [("V1", V1), ("V2", V2)]:
            t = lista(a - 1 for a in anos)
            d = sql(f"""SELECT c.{col} grupo,
                          count(r1.TX_ABAND_FUN_AF) "EF-AF {nome}", count(r1.TX_ABAND_MED) "EM {nome}"
                        FROM censo c LEFT JOIN rend r1 ON r1.escola=c.escola AND r1.ano=c.ano+1
                        WHERE c.situacao=1 AND c.ano IN ({t}) GROUP BY 1""").set_index("grupo")
            partes.append(d)
        d = pd.concat(partes, axis=1).reset_index()
        d = d[["grupo", "EF-AF V1", "EF-AF V2", "EM V1", "EM V2"]].fillna(0)
        d[d.columns[1:]] = d[d.columns[1:]].astype(int)
        d = d.sort_values("EF-AF V2", ascending=False)
        out[col] = salvar_tab(d, f"grupos_{col}")
    return out


def fundamental_regime():
    """EF-AF e EF-AI por rede × localização, 2015–2024, com n."""
    return salvar_tab(sql("""
        SELECT ano, dep_rend dependencia, NO_LOCALIZACAO localizacao,
               count(TX_ABAND_FUN_AF) n_af, round(avg(TX_ABAND_FUN_AF),1) aband_af, round(avg(TX_REPROV_FUN_AF),1) reprov_af,
               count(TX_ABAND_FUN_AI) n_ai, round(avg(TX_ABAND_FUN_AI),1) aband_ai, round(avg(TX_REPROV_FUN_AI),1) reprov_ai
        FROM rend WHERE dep_rend IN ('Estadual','Municipal') GROUP BY ALL ORDER BY 2,3,1"""), "fundamental_rede_localizacao")


def fundamental_series():
    return salvar_tab(sql("""
        SELECT ano, dep_rend dependencia, count(TX_ABAND_FUN_AF) n_escolas,
               round(avg(TX_ABAND_FUN_06),1) "ab 6º", round(avg(TX_ABAND_FUN_07),1) "ab 7º",
               round(avg(TX_ABAND_FUN_08),1) "ab 8º", round(avg(TX_ABAND_FUN_09),1) "ab 9º",
               round(avg(TX_REPROV_FUN_06),1) "rep 6º", round(avg(TX_REPROV_FUN_07),1) "rep 7º",
               round(avg(TX_REPROV_FUN_08),1) "rep 8º", round(avg(TX_REPROV_FUN_09),1) "rep 9º"
        FROM rend WHERE ano>=2019 AND dep_rend IN ('Estadual','Municipal') GROUP BY 1,2 ORDER BY 2,1"""), "fundamental_series")


def peso_estadual_af():
    return sql("""SELECT ano, count(*) FILTER (dep_rend='Estadual') estadual, count(*) total,
                  round(100.0*count(*) FILTER (dep_rend='Estadual')/count(*),1) pct_estadual
                  FROM rend WHERE TX_ABAND_FUN_AF IS NOT NULL AND dep_rend IN ('Estadual','Municipal')
                  AND ano IN (2023, 2024) GROUP BY 1 ORDER BY 1""")


# ---------- cor/raça
def raca_nd():
    return salvar_tab(sql("""
        SELECT ano, dependencia, sum(mat) matriculas, sum(mat_raca_nd) nao_declaradas,
               round(100.0*sum(mat_raca_nd)/sum(mat),1) pct_nd
        FROM censo WHERE situacao=1 AND mat>0 GROUP BY 1,2 ORDER BY 1,2"""), "raca_nao_declarada")


def raca_estimada():
    """Estimativa: declaradas + não declaradas distribuídas pela composição do município
    (IBGE 2022, pop. 5–19 anos). Agregada por grupo; nunca por estudante."""
    est = ", ".join(f"sum(mat_{r.lower()} + mat_raca_nd * b.raca_{r.lower()}_5a19/100) est_{r.lower()}" for r in RACAS)
    dec = ", ".join(f"sum(mat_{r.lower()}) dec_{r.lower()}" for r in RACAS)
    base = """FROM censo c JOIN ibge b ON b.CO_MUNICIPIO=c.municipio
              WHERE c.situacao=1 AND c.mat>0 AND c.ano=2022"""
    tot = sql(f"SELECT sum(mat) mat, sum(mat_raca_nd) nd, {dec}, {est} {base}")
    por = {}
    for col in ["localizacao", "loc_diferenciada", "dependencia"]:
        por[col] = sql(f"SELECT {col} grupo, sum(mat) mat, round(100.0*sum(mat_raca_nd)/sum(mat),1) pct_nd, "
                       f"{dec}, {est} {base} GROUP BY 1 ORDER BY 2 DESC")
    ibge_pa = sql("SELECT " + ", ".join(
        f"sum(raca_{r.lower()}_5a19 * pop_2022)/sum(pop_2022) ibge_{r.lower()}" for r in RACAS) + " FROM ibge")
    return tot, por, ibge_pa


def tab_raca(df):
    """Converte contagens em % (declarada entre as declaradas; estimada no total)."""
    out = pd.DataFrame({"grupo": df.grupo, "matrículas": df.mat.astype(int), "% não decl.": df.pct_nd})
    dec_tot = df[[f"dec_{r.lower()}" for r in RACAS]].sum(axis=1)
    for r, ab in [("PARDA", "parda"), ("PRETA", "preta"), ("BRANCA", "branca"), ("INDIGENA", "indíg.")]:
        k = r.lower()
        out[f"{ab} decl."] = (100 * df[f"dec_{k}"] / dec_tot).round(1)
        out[f"{ab} est."] = (100 * df[f"est_{k}"] / df.mat).round(1)
    return out


# ---------- INSE × IBGE
def inse_vies():
    return salvar_tab(sql("""
        SELECT c.ano, c.dependencia, c.localizacao, count(*) escolas, count(i.CO_ENTIDADE) com_inse,
               round(100.0*count(i.CO_ENTIDADE)/count(*),1) pct_com_inse, round(median(c.mat),0) mediana_mat
        FROM censo c LEFT JOIN inse i ON i.CO_ENTIDADE=c.escola AND i.NU_ANO_SAEB=c.ano
        WHERE c.situacao=1 AND c.ano IN (2019,2021,2023) AND (c.mat_af>0 OR c.mat_med>0 OR c.QT_MAT_FUND_AI::INT>0)
          AND c.dependencia IN ('Estadual','Municipal')
        GROUP BY 1,2,3 ORDER BY 1,2,3"""), "inse_cobertura")


def inse_ibge():
    """Relação entre INSE médio do município (escolas com INSE, 2021) e indicadores do IBGE."""
    m = sql("""SELECT b.CO_MUNICIPIO, any_value(b.pib_per_capita_2022) pib_per_capita_2022,
                      any_value(b.pct_alfabetizados_15mais) pct_alfabetizados_15mais,
                      any_value(b.pct_pop_rural) pct_pop_rural, any_value(b.densidade) densidade,
                      any_value(b.raca_branca_5a19) raca_branca_5a19, any_value(b.pct_indigena) pct_indigena,
                      any_value(b.pct_quilombola) pct_quilombola,
                      sum(i.INSE_VALOR*i.QTD_ALUNOS_INSE)/sum(i.QTD_ALUNOS_INSE) inse_mun, count(*) n_escolas_inse
               FROM inse i JOIN censo c ON c.escola=i.CO_ENTIDADE AND c.ano=i.NU_ANO_SAEB
               JOIN ibge b ON b.CO_MUNICIPIO=c.municipio WHERE i.NU_ANO_SAEB=2021 GROUP BY 1""")
    vars_ = {"pib_per_capita_2022": "PIB per capita 2022", "pct_alfabetizados_15mais": "% alfabetizados 15+",
             "pct_pop_rural": "% pop. rural", "densidade": "densidade", "raca_branca_5a19": "% brancos 5–19",
             "pct_indigena": "% indígenas", "pct_quilombola": "% quilombolas"}
    cor = pd.DataFrame([[rot, round(m["inse_mun"].corr(m[v], method="spearman"), 2), len(m)]
                        for v, rot in vars_.items()], columns=["indicador IBGE", "Spearman c/ INSE municipal", "n municípios"])
    return m, salvar_tab(cor, "inse_ibge_correlacao")


def ideb_cobertura():
    """Escolas com taxa de abandono EF-AF no ano × têm IDEB EF-AF na edição do mesmo ano."""
    return salvar_tab(sql("""
        SELECT r.ano, c.dependencia, c.localizacao, count(*) escolas_af, count(i.ideb) com_ideb,
               round(100.0*count(i.ideb)/count(*),1) pct_com_ideb, round(avg(i.ideb),2) ideb_medio,
               round(avg(r.TX_ABAND_FUN_AF) FILTER (i.ideb IS NULL),1) aband_sem_ideb,
               round(avg(r.TX_ABAND_FUN_AF) FILTER (i.ideb IS NOT NULL),1) aband_com_ideb
        FROM rend r JOIN censo c USING (ano, escola)
        LEFT JOIN ideb i ON i.CO_ENTIDADE=r.escola AND i.ano=r.ano AND i.etapa='EF-AF'
        WHERE r.TX_ABAND_FUN_AF IS NOT NULL AND r.ano IN (2015,2017,2019,2021,2023)
          AND c.dependencia IN ('Estadual','Municipal')
        GROUP BY 1,2,3 ORDER BY 1,2,3"""), "ideb_cobertura")


# ---------- porte
def porte_estratos():
    porte = """CASE WHEN mat_af<20 THEN '1: <20' WHEN mat_af<50 THEN '2: 20–49'
                    WHEN mat_af<100 THEN '3: 50–99' ELSE '4: 100+' END"""
    agg = """count(*) n, round(avg(TX_ABAND_FUN_AF),1) media, round(median(TX_ABAND_FUN_AF),1) mediana,
             round(stddev(TX_ABAND_FUN_AF),1) dp, round(100*avg((TX_ABAND_FUN_AF=0)::INT),1) pct_zero,
             round(100*avg((TX_ABAND_FUN_AF>=25)::INT),1) pct_ge25"""
    linhas = []
    for nome, anos in [("V1", V1), ("V2", V2)]:
        base = f"""FROM censo c JOIN rend r USING (ano, escola)
                   WHERE r.TX_ABAND_FUN_AF IS NOT NULL AND c.mat_af>0 AND c.ano IN ({lista(anos)})
                   AND c.dependencia IN ('Estadual','Municipal')"""
        for grp in ["'Geral'", porte, f"{porte} || ' | ' || localizacao",
                    f"{porte} || ' | ' || localizacao || ' | ' || dependencia"]:
            linhas.append(sql(f"SELECT '{nome}' versao, {grp} estrato, {agg} {base} GROUP BY 2 ORDER BY 2"))
    return salvar_tab(pd.concat(linhas, ignore_index=True), "porte_estratos")


def consistencia():
    d = {}
    d["loc"] = one("SELECT round(100*avg((c.localizacao = r.NO_LOCALIZACAO)::INT),2) FROM censo c JOIN rend r USING (ano, escola)")[0]
    d["dep"] = one(f"""SELECT round(100*avg((replace(c.dependencia,'{ROTULO_PRIVADA}','Privada') = r.dep_rend)::INT),2)
                      FROM censo c JOIN rend r USING (ano, escola)""")[0]
    d["rend_sem_mat_af"] = one("""SELECT count(*) FROM censo c JOIN rend r USING (ano, escola)
        WHERE r.TX_ABAND_FUN_AF IS NOT NULL AND coalesce(c.mat_af,0)=0""")[0]
    d["soma100"] = one("SELECT count(*) FROM rend WHERE abs(TX_APROV_FUN+TX_REPROV_FUN+TX_ABAND_FUN-100) > 0.2")[0]
    d["ibge_match"] = one("""SELECT count(DISTINCT c.municipio), count(DISTINCT b.CO_MUNICIPIO)
        FROM censo c LEFT JOIN ibge b ON b.CO_MUNICIPIO=c.municipio""")
    return d


# =================================================================== figuras
def fig_cobertura(cob):
    fig, ax = plt.subplots(figsize=(11, 4))
    for col, rot in [("em_atividade", "Em atividade (Censo)"), ("com_rendimento", "Com taxas de rendimento"),
                     ("com_aband_af", "Com abandono EF-AF"), ("com_aband_em", "Com abandono EM"),
                     ("com_inse", "Com INSE (só 2019/21/23)")]:
        d = cob[cob[col] > 0]
        ax.plot(d.ano, d[col], marker="o", label=rot)
        base = d.em_atividade if col != "em_atividade" else None
        for i, (x, y) in enumerate(zip(d.ano, d[col])):
            txt = n_pct(y, base.iloc[i]) if base is not None else n_pct(y, None)
            ax.annotate(txt, (x, y), textcoords="offset points", xytext=(0, 5), ha="center", fontsize=5.2)
    ax.axvspan(2022.5, 2024.5, color="red", alpha=.06)
    ax.set_xticks(range(2015, 2025))
    ax.set_ylabel("nº de escolas")
    ax.set_title("Cobertura por ano: escolas do Pará em cada base (n e % das escolas em atividade)")
    ax.legend(fontsize=7, ncol=2, loc="center left")
    return fig_salvar(fig, "cobertura")


def fig_ausentes(aus):
    fig, ax = plt.subplots(figsize=(11, 5))
    im = ax.imshow(aus.T.values, aspect="auto", cmap="Reds", vmin=0, vmax=100)
    ax.set_yticks(range(len(aus.columns)), aus.columns, fontsize=7.5)
    ax.set_xticks(range(len(aus.index)), aus.index)
    for (j, i), v in np.ndenumerate(aus.T.values):
        if v > 0:
            ax.text(i, j, f"{v:.0f}", ha="center", va="center", fontsize=6.5, color="white" if v > 60 else "black")
    fig.colorbar(im, ax=ax, label="% ausente")
    ax.set_title("Dados ausentes (%) em variáveis candidatas, escolas em atividade")
    return fig_salvar(fig, "ausentes_heatmap")


def fig_fundamental(fr):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, loc in zip(axs, ["Urbana", "Rural"]):
        for dep in ["Estadual", "Municipal"]:
            d = fr[(fr.dependencia == dep) & (fr.localizacao == loc)]
            ax.plot(d.ano, d.aband_af, marker="o", color=CORES_REDE[dep], label=f"{dep}: abandono")
            ax.plot(d.ano, d.reprov_af, marker="x", ls="--", color=CORES_REDE[dep], alpha=.6, label=f"{dep}: reprovação")
            for x, y, n in zip(d.ano, d.aband_af, d.n_af):
                if x in (2015, 2022, 2023, 2024):
                    tot = fr[fr.ano == x].n_af.sum()
                    ax.annotate(f"n={n_pct(n, tot, 0)}", (x, y), textcoords="offset points", xytext=(0, -11), ha="center",
                                fontsize=6, color=CORES_REDE[dep])
        ax.axvspan(2019.5, 2021.5, color="orange", alpha=.12)
        ax.axvspan(2022.5, 2024.5, color="red", alpha=.08)
        ax.set_title(f"EF Anos Finais, escolas {loc.lower()}s")
        ax.set_xticks(range(2015, 2025))
        ax.tick_params(axis="x", rotation=45)
    axs[0].set_ylabel("taxa média entre escolas (%)")
    axs[0].legend(fontsize=7)
    return fig_salvar(fig, "fundamental_af_rede_localizacao")


def fig_series(fs):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for ax, dep in zip(axs, ["Estadual", "Municipal"]):
        d = fs[fs.dependencia == dep].set_index("ano")
        for ano, cor in zip([2021, 2022, 2023, 2024], ["#bdbdbd", "#636363", "#e6550d", "#a63603"]):
            if ano in d.index:
                ax.plot(["6º", "7º", "8º", "9º"], d.loc[ano, ["ab 6º", "ab 7º", "ab 8º", "ab 9º"]].values,
                        marker="o", color=cor, label=f"{ano} (n={d.loc[ano, 'n_escolas']})")
        ax.set_title(f"Abandono por série, rede {dep.lower()}")
        ax.legend(fontsize=7)
    axs[0].set_ylabel("% (média entre escolas)")
    return fig_salvar(fig, "fundamental_series")


def fig_raca(rc):
    fig, ax = plt.subplots(figsize=(11, 3.8))
    for dep, cor in CORES_REDE.items():
        d = rc[rc.dependencia == dep]
        ax.plot(d.ano, d.pct_nd, marker="o", label=dep, color=cor)
    for x, y, m in rc[rc.dependencia == "Municipal"][["ano", "pct_nd", "matriculas"]].values:
        ax.annotate(f"{m/1e6:.2f} mi", (x, y), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=6)
    ax.set_xticks(range(2015, 2025))
    ax.set_ylabel("% matrículas")
    ax.set_ylim(0, 100)
    ax.set_title("Cor/raça não declarada (% das matrículas), por rede (anotação: matrículas municipais)")
    ax.legend(fontsize=8)
    return fig_salvar(fig, "raca_nao_declarada")


def fig_raca_comp(tot, ibge_pa):
    dec_tot = sum(tot[f"dec_{r.lower()}"].iloc[0] for r in RACAS)
    cats, k = ["Parda", "Branca", "Preta", "Indígena"], ["parda", "branca", "preta", "indigena"]
    dec = [100 * tot[f"dec_{x}"].iloc[0] / dec_tot for x in k]
    est = [100 * tot[f"est_{x}"].iloc[0] / tot["mat"].iloc[0] for x in k]
    ibg = [ibge_pa[f"ibge_{x}"].iloc[0] for x in k]
    x = np.arange(len(cats))
    fig, ax = plt.subplots(figsize=(11, 3.8))
    for i, (v, rot, c) in enumerate([(dec, "Só declaradas (Censo Escolar)", "#9ecae1"),
                                      (est, "Estimada (declaradas + ND pelo IBGE municipal)", "#3182bd"),
                                      (ibg, "IBGE 2022, pop. 5–19 anos (PA)", "#fdae61")]):
        ax.bar(x + (i - 1) * .27, v, .27, label=rot, color=c)
        for xi, vi in zip(x, v):
            ax.text(xi + (i - 1) * .27, vi + 1, f"{vi:.1f}", ha="center", fontsize=7)
    ax.set_xticks(x, cats)
    ax.set_ylabel("%")
    ax.set_title(f"Composição racial, 2022: {int(tot['mat'].iloc[0]):,} matrículas, "
                 f"{100*tot['nd'].iloc[0]/tot['mat'].iloc[0]:.0f}% sem declaração".replace(",", "."))
    ax.legend(fontsize=8)
    return fig_salvar(fig, "raca_estimada")


def fig_inse(iv):
    d = iv[iv.ano == 2021].copy()
    d["grupo"] = d.dependencia + "\n" + d.localizacao
    fig, ax = plt.subplots(figsize=(11, 3.8))
    ax.bar(d.grupo, d.pct_com_inse, color=["#c0392b" if l == "Rural" else "#2c7fb8" for l in d.localizacao])
    for x, (v, n, k) in enumerate(zip(d.pct_com_inse, d.escolas, d.com_inse)):
        ax.text(x, v + 1.5, f"{v:.0f}%\n({k} de {n})", ha="center", fontsize=8)
    ax.set_ylim(0, 115)
    ax.set_ylabel("% escolas com INSE")
    ax.set_title("Cobertura do INSE 2021 por rede e localização (escolas públicas em atividade)")
    return fig_salvar(fig, "inse_cobertura")


def fig_inse_ibge(m):
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.6))
    for ax, v, rot in zip(axs, ["pct_alfabetizados_15mais", "pib_per_capita_2022", "pct_pop_rural"],
                          ["% alfabetizados 15+ (IBGE)", "PIB per capita 2022 (R$, log)", "% pop. rural (IBGE)"]):
        ax.scatter(m[v], m.inse_mun, s=np.clip(m.n_escolas_inse, 5, 80), alpha=.5, color="#3182bd")
        if "pib" in v:
            ax.set_xscale("log")
        ax.set_xlabel(rot, fontsize=8)
        ax.set_title(f"ρ = {m.inse_mun.corr(m[v], method='spearman'):.2f} (n={len(m)} municípios)", fontsize=9)
    axs[0].set_ylabel("INSE médio do município\n(escolas com INSE, 2021)")
    return fig_salvar(fig, "inse_x_ibge")


def fig_porte(pe):
    d = pe[(pe.versao == "V1") & pe.estrato.str.count(r"\|").eq(2)].copy()
    d[["porte", "loc", "dep"]] = d.estrato.str.split(r" \| ", expand=True)
    piv_m = d.pivot_table(index=["dep", "loc"], columns="porte", values="media")
    piv_n = d.pivot_table(index=["dep", "loc"], columns="porte", values="n")
    fig, ax = plt.subplots(figsize=(11, 3.6))
    im = ax.imshow(piv_m.values, cmap="Reds", aspect="auto")
    for (i, j), v in np.ndenumerate(piv_m.values):
        n = piv_n.values[i, j]
        ax.text(j, i, f"{v:.1f}%\nn={n_pct(0 if np.isnan(n) else n, np.nansum(piv_n.values))}",
                ha="center", va="center", fontsize=7.5,
                color="white" if v > np.nanmax(piv_m.values) * .7 else "black")
    ax.set_xticks(range(piv_m.shape[1]), [c.split(": ")[1] + " matr." for c in piv_m.columns])
    ax.set_yticks(range(piv_m.shape[0]), [f"{a} / {b}" for a, b in piv_m.index])
    fig.colorbar(im, ax=ax, label="abandono médio EF-AF (%)")
    ax.set_title("Abandono EF-AF por porte × rede × localização (V1; n = escola-ano e % do total)")
    return fig_salvar(fig, "porte_estratos")


# =================================================================== relatório
def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    inv, cob = inventario(), cobertura()
    col_ano, n_cols, n_todos, n_parciais = esquema()
    aus, gr = ausentes(), grupos()
    fr, fs, pe_af = fundamental_regime(), fundamental_series(), peso_estadual_af()
    rnd = raca_nd()
    tot, rac_por, ibge_pa = raca_estimada()
    iv, (m_inse, cor_inse) = inse_vies(), inse_ibge()
    pe, cons = porte_estratos(), consistencia()
    icob = ideb_cobertura()
    ibge = sql("SELECT * FROM ibge")
    nd_med = rnd[rnd.ano < 2024].pct_nd.median()
    p23, p24 = pe_af.pct_estadual.iloc[0], pe_af.pct_estadual.iloc[1]

    r = Relatorio(SAIDA, "Análise 1: Auditoria e qualidade dos dados (Pará, 2015–2024)")
    r.secao("Pergunta")
    r.paragrafo("Os dados utilizados apresentam problemas de representatividade, completude ou qualidade que "
                "possam afetar a construção e a interpretação dos modelos?")
    r.secao("Desenho: duas versões do experimento")
    r.itens([f"V1 (sem 2023–24): desfechos em {', '.join(map(str, V1))}.",
             f"V2 (com 2023–24): desfechos em {', '.join(map(str, V2))}; 2023–24 sinalizados como "
             "'regime novo' da rede estadual (progressão continuada).",
             "Nas duas versões, 2020–21 (pandemia) fica fora do desfecho. O alvo é RISCO DE ABANDONO; "
             "comparar V1 × V2 mede quanto a mudança de registro de 2023–24 interfere no modelo."])

    r.secao("Resumo dos achados")
    r.itens([
        f"2023–24 NO FUNDAMENTAL: o efeito do novo regime se concentra na rede estadual, que tem só "
        f"{p23:.0f}% das escolas com EF-AF ({pe_af.estadual.iloc[0]} de {pe_af.total.iloc[0]} em 2023). "
        "A rede municipal mantém abandono plausível e em queda gradual. A V2 é viável no EF-AF.",
        f"COR/RAÇA: ~{nd_med:.0f}% das matrículas sem declaração. Estimamos a composição combinando as declaradas "
        "com a composição racial do município (IBGE 2022, 5–19 anos). A estimativa é EXPLÍCITA, agregada e nunca individual.",
        "INSE × IBGE: o INSE cobre ~92–98% das escolas urbanas e só ~25% das municipais rurais. Os indicadores do "
        "IBGE cobrem 100% dos municípios e se correlacionam com o INSE municipal, servindo de contexto complementar.",
        "PORTE: escolas pequenas têm taxas instáveis. Mostramos o geral e os estratos porte × localização × rede, sempre com n.",
        "ETAPA: o EM é quase todo estadual e urbano; fairness por grupo étnico-territorial só é viável no EF-AF.",
        f"CONSISTÊNCIA: chaves únicas; localização confere {cons['loc']}%, rede {cons['dep']}%; "
        f"IBGE casa {cons['ibge_match'][1]}/{cons['ibge_match'][0]} municípios. A rede privada aparece como "
        f"'{ROTULO_PRIVADA}' (o INEP mudou o rótulo em 2016)."])

    r.secao("1. Inventário das bases")
    r.tabela(inv, "Tabela 1. Bases integradas (recorte Pará)")
    r.paragrafo(f"Chaves: escola-ano (NU_ANO_CENSO, CO_ENTIDADE) para o INEP; CO_MUNICIPIO (7 dígitos) para o IBGE. "
                f"O Censo tem {n_cols} colunas na união dos anos; {n_todos} existem em todos os anos e "
                f"{n_parciais} aparecem ou somem ao longo da série.")
    r.tabela(pd.DataFrame([col_ano.colunas.values], columns=col_ano.ano.astype(str)),
             "Tabela 2. Colunas do Censo com algum dado, por ano", fonte=7)

    r.secao("2. Cobertura e universo de análise")
    r.figura(fig_cobertura(cob), "Figura 1. Escolas por ano em cada base (n anotado). Faixa vermelha: "
             "2023–24 (regime novo da rede estadual), incluídos só na V2.")
    t = colunas_pct(cob, ["em_atividade"], cob.cadastradas)
    t = colunas_pct(t.assign(em_atividade_n=cob.em_atividade), ["com_rendimento", "com_aband_af", "com_aband_em", "com_inse"],
                    cob.em_atividade).drop(columns="em_atividade_n")
    t["cadastradas"] = t.cadastradas.map(milhar)
    t.loc[~cob.ano.isin([2019, 2021, 2023]), "com_inse"] = "– (sem edição)"
    r.tabela(t, "Tabela 3. Escolas por ano e base. % de 'em_atividade' sobre cadastradas; demais % sobre em_atividade", fonte=6.5)

    r.secao("3. Dados ausentes")
    r.figura(fig_ausentes(aus), "Figura 2. Ausência em variáveis candidatas (escolas em atividade).")
    r.paragrafo("A ausência por falha de preenchimento é baixa (≤ 2%, concentrada em 2022). Os problemas são "
                "estruturais: QT_TRANSP_PUBLICO só existe a partir de 2023, e IN_BANDA_LARGA fica 40–60% ausente "
                "a partir de 2022 (pergunta condicionada a ter internet). Features: só variáveis presentes em "
                "todos os anos da versão usada; banda larga recodificada (0 quando não há internet).")

    r.secao("4. Representatividade dos grupos (quantidades)")
    nomes = {"localizacao": "Localização", "dependencia": "Dependência administrativa",
             "loc_diferenciada": "Localização diferenciada (harmonizada)"}
    for i, (k, df) in enumerate(gr.items()):
        r.tabela(colunas_pct(df, df.columns[1:]), f"Tabela 4{'abc'[i]}. {nomes[k]}: nº de escola-ano com desfecho em "
                 "t+1, por etapa e versão (% sobre o total da coluna)", fonte=7)
    r.itens(["EF-AF: todos os grupos têm centenas a milhares de escola-ano; a V2 acrescenta dois anos de desfecho.",
             "EM: quase só rede estadual (municipal ≈ 0); indígena e quilombola com poucas dezenas. Fairness "
             "étnico-territorial no EM é inviável; EM fica como análise secundária (rural × urbana, rede estadual).",
             "Federal: n muito pequeno; fora das métricas de fairness.",
             f"'{ROTULO_PRIVADA}': fora do foco de política pública; proposta de excluir do modelo principal."])

    r.secao("5. Ensino Fundamental em 2023–2024: contexto e detalhamento")
    r.paragrafo("Contexto: em 2023 a SEDUC-PA substituiu o regime seriado pela progressão continuada em ciclos na "
                "rede estadual (reprovação só em anos de fechamento de ciclo), e a Lei estadual 10.181/2023 "
                "(Escola que Transforma) passou a premiar escolas estaduais por metas, entre elas a aprovação. As redes "
                "MUNICIPAIS, que concentram o EF, têm regras próprias e não são regidas por essas normas estaduais. "
                "No plano nacional, 2023–24 também tem recomposição pós-pandemia e, no EM, o Pé-de-Meia (2024).")
    r.figura(fig_fundamental(fr), "Figura 3. EF Anos Finais por rede e localização (n anotado). Na rede estadual, "
             "abandono e reprovação vão a ~1% em 2023; na municipal, a queda é gradual e a reprovação segue ~8–12%.")
    r.figura(fig_series(fs), "Figura 4. Abandono por série (n = escolas). Na rede estadual em 2023, o 6º e o 8º anos "
             "zeram (meio de ciclo) e o 7º e o 9º mantêm resíduo. Na municipal, o perfil por série se mantém.")
    t = fs[fs.ano >= 2021][["ano", "dependencia", "n_escolas", "ab 6º", "ab 7º", "ab 8º", "ab 9º",
                            "rep 6º", "rep 7º", "rep 8º", "rep 9º"]]
    t = colunas_pct(t, ["n_escolas"], t.groupby("ano").n_escolas.transform("sum"))
    r.tabela(t, "Tabela 5. EF-AF por série (média entre escolas, %), 2021–2024. n_escolas: % do total do ano", fonte=6.5)
    t2 = fr[(fr.ano >= 2021)][["ano", "dependencia", "localizacao", "n_af", "aband_af", "reprov_af",
                               "n_ai", "aband_ai", "reprov_ai"]]
    t2 = colunas_pct(t2, ["n_af"], t2.groupby("ano").n_af.transform("sum"))
    t2 = colunas_pct(t2, ["n_ai"], fr[fr.ano >= 2021].groupby("ano").n_ai.transform("sum"))
    r.tabela(t2, "Tabela 6. EF-AF e EF-AI por rede e localização, 2021–2024 (n = escolas com taxa; % do total do ano)", fonte=6.3)
    r.itens([f"Peso do regime novo: a rede estadual é {p23:.0f}% (2023) e {p24:.0f}% (2024) das escolas com EF-AF. "
             "O impacto nos rótulos da V2 é limitado e localizado.",
             "Anos Iniciais (EF-AI): abandono já é baixo (~1–2%) em todas as redes; pouca informação para o modelo.",
             "Na V2, incluir um indicador 'regime novo' (rede estadual × ano ≥ 2023) e reportar as métricas com e "
             "sem essas escolas, para separar o risco de abandono da mudança de registro.",
             "Comparar V1 × V2 nas Análises 3 e 5 é, em si, uma evidência sobre a robustez do modelo a mudanças de política."])

    r.secao("6. Cor/raça: escassez de declaração e estimativa pelo IBGE")
    r.figura(fig_raca(rnd), "Figura 5. Cor/raça não declarada nas matrículas, por rede.")
    r.paragrafo("Método de estimativa (explícito): para cada escola, matrículas estimadas da cor k = declaradas k + "
                "(não declaradas × % da cor k na população de 5–19 anos do município, IBGE 2022). Somamos por grupo "
                "de escolas. Motivo: com ~40–45% sem declaração, as proporções só das declaradas são enviesadas, "
                "porque a não declaração varia por rede e região. O IBGE é a melhor informação disponível sobre quem "
                "vive no município.")
    r.figura(fig_raca_comp(tot, ibge_pa), "Figura 6. Pará, 2022: composição só das declaradas, estimada e IBGE 5–19 anos.")
    rotulos = {"localizacao": "localização", "loc_diferenciada": "localização diferenciada", "dependencia": "rede"}
    for i, (k, df) in enumerate(rac_por.items()):
        t = tab_raca(df)
        salvar_tab(t, f"raca_estimada_{k}")
        r.tabela(colunas_pct(t, ["matrículas"]), f"Tabela 7{'abc'[i]}. Composição racial por {rotulos[k]}, 2022 "
                 "(decl. = % entre declaradas; est. = estimada no total)", fonte=6.5)
    r.itens(["Hipótese do método: dentro do município, quem não declara tem a mesma composição da população "
             "de 5–19 anos. Isso falha onde a escola difere do município: em escolas de terra indígena, a "
             "imputação SUBESTIMA indígenas. Por isso usamos a localização diferenciada como grupo, e não a raça estimada.",
             "Uso permitido: descrever e contextualizar grupos de escolas e testar sensibilidade. Uso NÃO permitido: "
             "atribuir raça a estudantes ou escolas individualmente, ou usar como atributo sensível 'observado'.",
             "Evidência do limite: em escolas de terra indígena, os indígenas são 89% entre as declaradas e 83% na "
             "estimada; em escolas quilombolas, os pretos são 31% entre as declaradas e 24% na estimada. A imputação "
             "municipal 'dilui' grupos concentrados.",
             "Como sensibilidade, reportar sempre as duas leituras (só declaradas × estimada)."])

    r.secao("7. INSE e indicadores do IBGE")
    r.figura(fig_inse(iv), "Figura 7. Cobertura do INSE (com quantidades). Escolas rurais municipais ficam "
             "majoritariamente sem INSE.")
    r.paragrafo("Por que usar o IBGE aqui: o INSE só existe para escolas avaliadas no SAEB, em geral urbanas e "
                "maiores. Usá-lo sozinho excluiria justamente as escolas mais vulneráveis (viés de seleção). Os "
                "indicadores municipais do IBGE existem para 100% das escolas e iluminam o contexto que o INSE não "
                "alcança. Abaixo verificamos se apontam na mesma direção.")
    r.figura(fig_inse_ibge(m_inse), "Figura 8. INSE médio do município (ponderado por alunos, 2021) × IBGE. "
             "Tamanho do ponto = nº de escolas com INSE.")
    r.tabela(cor_inse, "Tabela 8. Correlação de Spearman: INSE municipal × indicadores do IBGE")
    r.itens(["Direção coerente: o INSE municipal sobe com o PIB per capita (ρ≈0,74) e o % de brancos e cai com o "
             "% rural e o % quilombola. A alfabetização tem relação mais fraca (ρ≈0,33).",
             "Sinal contraintuitivo: o % indígena correlaciona POSITIVAMENTE com o INSE. Leitura provável: viés de "
             "seleção. Nesses municípios, as escolas indígenas (rurais e pequenas) quase não têm INSE, e a média "
             "municipal reflete só as escolas urbanas avaliadas. É mais uma evidência de que o INSE sozinho distorce "
             "a vulnerabilidade justamente onde ela é maior.",
             "O IBGE NÃO substitui o INSE: mede o município, não a escola nem seus alunos.",
             "Uso proposto: (a) INSE como grupo de vulnerabilidade no subconjunto coberto, sempre com a cobertura "
             "informada; (b) índice de contexto municipal (alfabetização, PIB per capita, % rural) para todo o "
             "universo, rotulado como 'contexto municipal (IBGE)'.",
             "O Censo 2022 é fixo no tempo: para anos anteriores a 2022, testar sensibilidade sem essas variáveis. "
             "O PIB é anual (2015–2023) e pode ser usado defasado."])

    r.secao("7b. IDEB: cobertura e viés")
    r.paragrafo("O IDEB por escola (INEP, divulgação 2025 com a série 2005–2025) combina a nota do SAEB com o "
                "indicador de rendimento. Como o INSE, depende do SAEB: só existe para escolas com turmas avaliadas "
                "e participação mínima. Abaixo, escolas com taxa de abandono EF-AF no ano × IDEB EF-AF na mesma edição.")
    t = icob[icob.ano.isin([2019, 2023])].copy()
    t = colunas_pct(t, ["com_ideb"], t.escolas_af).drop(columns="pct_com_ideb")
    t["escolas_af"] = t.escolas_af.map(milhar)
    r.tabela(t, "Tabela 8b. IDEB EF-AF: cobertura (% das escolas com abandono EF-AF), IDEB médio e abandono médio "
             "com × sem IDEB", fonte=6.5)
    r.itens(["Escolas SEM IDEB têm abandono médio maior que as com IDEB, sobretudo nas rurais municipais. "
             "Usar o IDEB como feature ou grupo seleciona as escolas de menor risco.",
             "O IDEB embute o indicador de rendimento (aprovação). Em 2023, o regime novo da rede estadual o "
             "infla (o IDEB EM do Pará saltou; relatório 01a). Usar só com a marcação de regime novo.",
             "Uso proposto: contexto e análise secundária (Análise 2); como feature, só a nota SAEB (sem o "
             "componente de rendimento) e com indicador de ausência. Nunca como filtro do universo.",
             "Edições ímpares apenas (2015, 2017, 2019, 2021, 2023, 2025). 2021 tem baixa participação (pandemia)."])

    r.secao("8. Escolas pequenas: estratificação")
    geral = pe[~pe.estrato.str.contains(r"\|")]
    geral = colunas_pct(geral, ["n"], geral.groupby("versao").n.transform("max"))
    r.tabela(geral, "Tabela 9. Abandono EF-AF: geral e por porte (redes estadual e municipal), V1 e V2. "
             "n: % do geral da versão")
    r.figura(fig_porte(pe), "Figura 9. Média por porte × rede × localização, com n em cada célula (V1).")
    r.itens(["Escolas pequenas (< 20 matrículas no EF-AF) concentram tanto zeros quanto taxas ≥ 25%: 1 ou 2 alunos "
             "mudam a taxa em dezenas de pontos.",
             "Em vez de descartar, propomos (a) manter todas no 'geral'; (b) reportar resultados por estrato de "
             "porte; (c) testar no modelo o porte como feature e/ou peso por matrícula.",
             "Escolas pequenas são majoritariamente rurais municipais. Qualquer filtro por porte é também uma "
             "decisão de equidade, e será sempre reportado com as quantidades afetadas.",
             "Exemplo do risco: as células mais escuras da Figura 9 (escolas urbanas com < 20 matrículas, ~22–23% "
             "de abandono) têm só n=13 e n=4 escola-ano. São médias de poucos casos, não um padrão.",
             "Tabela completa por estrato (incluindo V2): reports/tables/01_porte_estratos.csv."])

    r.secao("9. Consistência e integração")
    r.itens([f"Localização no rendimento × Censo: {cons['loc']}% de concordância.",
             f"Dependência: {cons['dep']}% de concordância (Particular/Privada unificado).",
             f"Escola-ano com abandono EF-AF sem matrícula EF-AF no Censo: {cons['rend_sem_mat_af']} "
             "(as taxas usam matrícula final/admissões).",
             f"Aprovação + reprovação + abandono ≠ 100: {cons['soma100']} linhas.",
             f"IBGE: {cons['ibge_match'][1]} de {cons['ibge_match'][0]} municípios casam."])

    r.secao("10. Contexto municipal (IBGE)")
    cols = ["pop_2022", "densidade", "pct_pop_rural", "pct_alfabetizados_15mais", "pct_indigena",
            "pct_quilombola", "raca_parda_5a19", "raca_preta_5a19", "pib_per_capita_2022"]
    resumo = ibge[cols].describe().T[["min", "25%", "50%", "75%", "max"]].round(1).reset_index()
    r.tabela(resumo.rename(columns={"index": "variável"}), "Tabela 10. Indicadores dos 144 municípios do Pará")

    r.secao("11. Contexto político e institucional")
    eventos = [
        ("2020–21", "Pandemia; Lei 14.040/2020 (normas excepcionais, continuum 2020–21).",
         "Aprovação quase automática em 2020; desfecho fora nas duas versões."),
        ("2022", "Implantação do Novo Ensino Médio (Lei 13.415/2017) na 1ª série.",
         "Mudança curricular no EM; possível efeito em permanência."),
        ("2023", "SEDUC-PA adota progressão continuada (ciclos) na rede estadual.",
         "Reprovação e abandono ~0 em anos de meio de ciclo (CONFIRMADO nos dados, EF e EM)."),
        ("nov/2023", "Lei estadual 10.181/2023, Escola que Transforma (bônus por metas; aprovação de 99% no EM).",
         "Incentivo para elevar a aprovação registrada."),
        ("2023+", "Novo Fundeb: complementação VAAR condicionada a indicadores.",
         "Possível incentivo nacional à melhora de fluxo (HIPÓTESE a verificar)."),
        ("2024", "Pé-de-Meia: incentivo financeiro à permanência no EM público.",
         "Queda real esperada do abandono no EM (drift); pouco efeito direto no EF.")]
    salvar_tab(pd.DataFrame(eventos, columns=["Periodo", "Evento", "Efeito esperado"]), "contexto_politico")
    for per, ev, ef in eventos:
        r.itens([f"{per}: {ev} Efeito esperado: {ef}"])
    r.paragrafo("Mudanças de regra e incentivos de meta (lei de Campbell) alteram o que o rótulo mede. Isso entra "
                "na matriz de riscos de Responsible AI (Análise 5), e a comparação V1 × V2 quantifica o efeito.")

    r.secao("12. Decisões e encaminhamentos")
    r.itens(["Duas versões: V1 (sem 2023–24) e V2 (com 2023–24, sinalizados). 2020–21 fora nas duas.",
             "Etapa-alvo principal: EF Anos Finais; EM secundário (rede estadual, rural × urbana).",
             f"Excluir '{ROTULO_PRIVADA}' e Federal do modelo principal (proposta).",
             "Grupos de fairness: rural × urbana; estadual × municipal; indígena e quilombola (localização "
             "diferenciada); vulnerabilidade via INSE (subconjunto) e contexto municipal IBGE (universo).",
             "Raça: escassez documentada; composição estimada pelo IBGE só para descrição/sensibilidade.",
             "Porte: sem descarte; estratificação e quantidades sempre reportadas.",
             "A confirmar com o orientador: limiar de alto risco."])

    r.secao("13. Fontes")
    r.itens(["INEP: IDEB por escola (divulgação 2025, série 2005–2025).",
             "INEP: Censo Escolar, Taxas de Rendimento, TDI, INSE (download.inep.gov.br; datas em docs/catalogo_dados.md).",
             "IBGE SIDRA: 4714, 9923, 9578, 9718, 9542, 9606 (Censo 2022) e 5938 (PIB dos municípios).",
             "Revista Cenarium: 'Com melhor desempenho e novas regras, Ideb do Pará alcança novo patamar'.",
             "SEDUC-PA: Instrução Normativa nº 27/2024 (metas Ideb 2023; Lei estadual 10.181/2023).",
             "Agência Gov/MEC e Insper/Instituto Sonho Grande/Instituto Natura: Pé-de-Meia.",
             "QEdu/Iede: alerta sobre reduções abruptas de rendimento em 2023.",
             "Fundeb/VAAR: hipótese, não verificada neste relatório."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
