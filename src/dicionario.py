"""Gera o dicionário de dados do projeto.

Uso: python -m src.dicionario
Saídas:
  docs/dicionario_dados.md               variáveis derivadas, painel, indicadores, IBGE e Censo usadas
  reports/tables/dicionario_dados.csv    TODAS as variáveis (inclui as 474 do Censo com descrição do INEP)

Para cada variável: arquivo, nome, descrição, tipo, unidade, anos com dado, granularidade, origem, % ausente.
As descrições do Censo vêm do dicionário oficial do INEP (2024; reserva: 2019 e 2015).
"""
import io
import re
import zipfile

import duckdb
import pandas as pd

from src.config import DATA_INTERIM, DATA_PROCESSED, DATA_RAW, ROOT, TABLES

INEP_CENSO = "INEP, Censo Escolar (microdados, tabela de escolas)"
INEP_REND = "INEP, Indicadores Educacionais: Taxas de Rendimento por escola"
INEP_TDI = "INEP, Indicadores Educacionais: Distorção idade-série por escola"
INEP_INSE = "INEP, Indicador de Nível Socioeconômico (SAEB)"
INEP_IDEB = "INEP, IDEB por escola (divulgação 2025, série histórica)"
IBGE = "IBGE, API SIDRA"
DERIV = "Derivada neste projeto"

ETAPAS = {"FUN": "EF total", "FUN_AI": "EF Anos Iniciais", "FUN_AF": "EF Anos Finais", "MED": "Ensino Médio",
          "MED_NS": "EM não seriado", **{f"FUN_{i:02d}": f"{i}º ano do EF" for i in range(1, 10)},
          **{f"MED_{i:02d}": f"{i}ª série do EM" for i in range(1, 5)}}
MEDIDA = {"APROV": "Taxa de aprovação", "REPROV": "Taxa de reprovação", "ABAND": "Taxa de abandono"}

# ------------------------------------------------------------------ descrições manuais
MANUAL = {
    # painel
    ("painel_escola_ano", "ano"): ("Ano t das features (ano do Censo)", "inteiro", "ano", DERIV),
    ("painel_escola_ano", "escola"): ("Código INEP da escola (CO_ENTIDADE)", "inteiro", "código", INEP_CENSO),
    ("painel_escola_ano", "CO_MUNICIPIO"): ("Código IBGE do município (7 dígitos)", "inteiro", "código", INEP_CENSO),
    ("painel_escola_ano", "dependencia"): ("Rede: Federal, Estadual, Municipal, Particular/Privada", "categoria", "–",
                                           "Derivada de TP_DEPENDENCIA (Censo)"),
    ("painel_escola_ano", "localizacao"): ("Localização: Urbana ou Rural", "categoria", "–", "Derivada de TP_LOCALIZACAO (Censo)"),
    ("painel_escola_ano", "loc_diferenciada"): (
        "Localização diferenciada harmonizada: Nenhuma, Assentamento, Terra indígena, Quilombola, Comunidade "
        "tradicional (código 8, criado em 2023). Códigos 2012–2018 recodificados (4→Nenhuma, 5→Terra indígena, "
        "6→Quilombola)", "categoria", "–",
        "Derivada de TP_LOCALIZACAO_DIFERENCIADA (Censo)"),
    ("painel_escola_ano", "t_aprov_af"): ("Taxa de aprovação EF-AF no ano t", "real", "%", INEP_REND),
    ("painel_escola_ano", "t_reprov_af"): ("Taxa de reprovação EF-AF no ano t", "real", "%", INEP_REND),
    ("painel_escola_ano", "t_aband_af"): ("Taxa de abandono EF-AF no ano t (histórico)", "real", "%", INEP_REND),
    ("painel_escola_ano", "t_aprov_em"): ("Taxa de aprovação EM no ano t", "real", "%", INEP_REND),
    ("painel_escola_ano", "t_reprov_em"): ("Taxa de reprovação EM no ano t", "real", "%", INEP_REND),
    ("painel_escola_ano", "t_aband_em"): ("Taxa de abandono EM no ano t (histórico)", "real", "%", INEP_REND),
    ("painel_escola_ano", "t_tdi_af"): ("Distorção idade-série EF-AF no ano t", "real", "%", INEP_TDI),
    ("painel_escola_ano", "t_tdi_em"): ("Distorção idade-série EM no ano t", "real", "%", INEP_TDI),
    ("painel_escola_ano", "ano_desfecho"): ("Ano do desfecho (t+1)", "inteiro", "ano", DERIV),
    ("painel_escola_ano", "y_aband_af"): ("DESFECHO: taxa de abandono EF-AF em t+1", "real", "%", INEP_REND),
    ("painel_escola_ano", "y_aband_em"): ("DESFECHO: taxa de abandono EM em t+1", "real", "%", INEP_REND),
    ("painel_escola_ano", "periodo_desfecho"): ("Período do desfecho: normal, pandemia (2020–21), regime_novo (2023–24)",
                                                "categoria", "–", DERIV),
    ("painel_escola_ano", "flag_pandemia_desfecho"): ("Desfecho em 2020–21", "booleano", "–", DERIV),
    ("painel_escola_ano", "flag_pandemia_features"): ("Features do ano t em 2020–21", "booleano", "–", DERIV),
    ("painel_escola_ano", "flag_regime_novo"): ("Rede estadual com desfecho em 2023–24 (progressão continuada)",
                                                "booleano", "–", DERIV),
    ("painel_escola_ano", "em_V1"): ("Pertence à versão V1_normal (desfechos 2016–19, 2022)", "booleano", "–", DERIV),
    ("painel_escola_ano", "em_V2"): ("Pertence à versão V2_com_regime_novo (V1 + 2023–24)", "booleano", "–", DERIV),
    ("painel_escola_ano", "em_V3"): ("Pertence à versão V3_completa (2016–2024)", "booleano", "–", DERIV),
    # INSE
    ("inse_pa", "NU_ANO_SAEB"): ("Edição do SAEB", "inteiro", "ano", INEP_INSE),
    ("inse_pa", "CO_ENTIDADE"): ("Código INEP da escola", "inteiro", "código", INEP_INSE),
    ("inse_pa", "QTD_ALUNOS_INSE"): ("Nº de alunos com questionário válido para o INSE", "inteiro", "alunos", INEP_INSE),
    ("inse_pa", "INSE_VALOR"): ("INSE médio da escola (2019: INSE_VALOR_ABSOLUTO; 2021+: MEDIA_INSE)", "real", "escala INSE", INEP_INSE),
    ("inse_pa", "INSE_CLASSIFICACAO"): ("Nível do INSE (I a VIII)", "categoria", "–", INEP_INSE),
    # IDEB
    ("ideb_pa", "CO_ENTIDADE"): ("Código INEP da escola", "inteiro", "código", INEP_IDEB),
    ("ideb_pa", "REDE"): ("Rede informada no IDEB", "categoria", "–", INEP_IDEB),
    ("ideb_pa", "etapa"): ("Etapa: EF-AI, EF-AF, EM", "categoria", "–", INEP_IDEB),
    ("ideb_pa", "ano"): ("Edição do IDEB (anos ímpares)", "inteiro", "ano", INEP_IDEB),
    ("ideb_pa", "ideb"): ("IDEB observado (VL_OBSERVADO) = nota padronizada × indicador de rendimento", "real", "0–10", INEP_IDEB),
    ("ideb_pa", "nota_saeb_media"): ("Nota média padronizada SAEB (VL_NOTA_MEDIA)", "real", "0–10", INEP_IDEB),
    ("ideb_pa", "nota_mat"): ("Proficiência média em Matemática (SAEB)", "real", "escala SAEB", INEP_IDEB),
    ("ideb_pa", "nota_port"): ("Proficiência média em Língua Portuguesa (SAEB)", "real", "escala SAEB", INEP_IDEB),
    ("ideb_pa", "indicador_rend"): ("Indicador de rendimento P (média harmônica das aprovações)", "real", "0–1", INEP_IDEB),
    ("ideb_pa", "meta"): ("Meta projetada do IDEB (VL_PROJECAO)", "real", "0–10", INEP_IDEB),
    # IBGE
    ("ibge_municipios_pa", "CO_MUNICIPIO"): ("Código IBGE do município", "inteiro", "código", IBGE),
    ("ibge_municipios_pa", "NO_MUNICIPIO_IBGE"): ("Nome do município", "texto", "–", IBGE),
    ("ibge_municipios_pa", "pop_2022"): ("População residente, Censo 2022 (tabela 4714)", "inteiro", "pessoas", IBGE),
    ("ibge_municipios_pa", "area_km2"): ("Área territorial (tabela 4714)", "real", "km²", IBGE),
    ("ibge_municipios_pa", "densidade"): ("Densidade demográfica (tabela 4714)", "real", "hab/km²", IBGE),
    ("ibge_municipios_pa", "pct_pop_rural"): ("% da população em domicílio rural (tabela 9923)", "real", "%", IBGE),
    ("ibge_municipios_pa", "pct_quilombola"): ("% de pessoas quilombolas (tabela 9578; '-' = 0)", "real", "%", IBGE),
    ("ibge_municipios_pa", "pct_indigena"): ("% de pessoas indígenas sobre a pop. residente (tabela 9718)", "real", "%", IBGE),
    ("ibge_municipios_pa", "pct_alfabetizados_15mais"): ("% alfabetizados, 15 anos ou mais (tabela 9542)", "real", "%", IBGE),
    ("ibge_municipios_pa", "vuln_mun_indice"): ("Índice de vulnerabilidade municipal: média dos z-scores de % rural, "
                                                 "−alfabetização e −log(PIB per capita)", "real", "desvios-padrão", DERIV),
    ("ibge_municipios_pa", "vuln_mun"): ("Tercil do índice de vulnerabilidade (T1 menor … T3 maior)", "texto", "categoria", DERIV),
    ("ibge_municipios_pa", "pib_per_capita_2022"): ("PIB 2022 / população 2022", "real", "R$", DERIV + " (IBGE 5938 e 4714)"),
}
for a in range(2015, 2024):
    MANUAL[("ibge_municipios_pa", f"pib_{a}")] = (f"PIB municipal a preços correntes, {a} (tabela 5938)", "real", "R$ mil", IBGE)
for cor in ["branca", "preta", "parda", "amarela", "indigena"]:
    MANUAL[("ibge_municipios_pa", f"raca_{cor}_5a19")] = (
        f"% de cor/raça {cor} na população de 5–19 anos, Censo 2022 (tabela 9606). Usado para estimar a "
        "composição das matrículas sem declaração", "real", "%", IBGE)
ID = {"NU_ANO_CENSO": "Ano de referência", "NO_REGIAO": "Região", "SG_UF": "UF", "CO_MUNICIPIO": "Código IBGE do município",
      "NO_MUNICIPIO": "Nome do município", "CO_ENTIDADE": "Código INEP da escola", "NO_ENTIDADE": "Nome da escola",
      "NO_LOCALIZACAO": "Localização (Urbana/Rural)", "NO_DEPENDENCIA": "Rede ('Particular' em 2015, 'Privada' 2016+)"}
for arq, fonte in [("rendimento_pa", INEP_REND), ("distorcao_pa", INEP_TDI)]:
    for c, d in ID.items():
        MANUAL[(arq, c)] = (d, "texto/inteiro", "–", fonte)
for m, dm in MEDIDA.items():
    for e, de in ETAPAS.items():
        MANUAL[("rendimento_pa", f"TX_{m}_{e}")] = (f"{dm}, {de}", "real", "%", INEP_REND)
for e, de in ETAPAS.items():
    MANUAL[("distorcao_pa", f"TDI_{e}")] = (f"Taxa de distorção idade-série, {de}", "real", "%", INEP_TDI)
for i in range(1, 9):
    MANUAL[("inse_pa", f"PC_NIVEL_{i}")] = (f"% de alunos no nível {i} do INSE", "real", "%", INEP_INSE)


def dicionario_inep() -> dict:
    """{variável: (descrição, tipo, categorias)} a partir dos dicionários oficiais (2024 > 2019 > 2015)."""
    desc = {}
    for ano in (2015, 2019, 2024):  # o mais recente sobrescreve
        z = zipfile.ZipFile(next((DATA_RAW / "censo_escolar").glob(f"*{ano}.zip")))
        n = next(x for x in z.namelist() if "icion" in x.lower() and x.endswith("xlsx") and "~$" not in x)
        abas = pd.read_excel(io.BytesIO(z.read(n)), sheet_name=None, header=None, dtype=str, engine="calamine")
        aba = next(v for k, v in abas.items() if "escola" in k.lower() or "unidade_coleta" in k.lower())
        for _, row in aba.iterrows():
            nome = str(row.iloc[1]).strip()
            if re.fullmatch(r"[A-Z][A-Z0-9_]+", nome):
                cat = "" if pd.isna(row.iloc[5]) else str(row.iloc[5]).replace("\n", "; ")
                desc[nome] = (str(row.iloc[2]).strip(), str(row.iloc[3]).strip(), cat[:200])
    return desc


def perfil(arquivo, ano_col):
    """Por coluna: % ausente e anos com algum dado."""
    con = duckdb.connect()
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{arquivo}'").fetchall()]
    linhas = []
    for c in cols:
        aus, anos = con.execute(f"""SELECT round(100 - 100.0*count("{c}")/count(*), 1),
                   string_agg(DISTINCT CASE WHEN "{c}" IS NOT NULL THEN {ano_col}::VARCHAR END, ',' ORDER BY
                   CASE WHEN "{c}" IS NOT NULL THEN {ano_col}::VARCHAR END)
                   FROM '{arquivo}'""").fetchone()
        linhas.append((c, aus, _intervalo(anos)))
    return linhas


def _intervalo(s):
    if not s:
        return "–"
    a = sorted({int(float(x)) for x in s.split(",") if x})
    if a == list(range(a[0], a[-1] + 1)) and len(a) > 2:
        return f"{a[0]}–{a[-1]}"
    return ", ".join(map(str, a))


ARQUIVOS = [  # (nome, caminho, coluna de ano, granularidade)
    ("painel_escola_ano", DATA_PROCESSED / "painel_escola_ano.parquet", "ano", "escola × ano t (desfecho t+1)"),
    ("rendimento_pa", DATA_INTERIM / "rendimento_pa.parquet", "NU_ANO_CENSO", "escola × ano"),
    ("distorcao_pa", DATA_INTERIM / "distorcao_pa.parquet", "NU_ANO_CENSO", "escola × ano"),
    ("inse_pa", DATA_INTERIM / "inse_pa.parquet", "NU_ANO_SAEB", "escola × edição SAEB"),
    ("ideb_pa", DATA_INTERIM / "ideb_pa.parquet", "ano", "escola × etapa × edição"),
    ("ibge_municipios_pa", DATA_INTERIM / "ibge_municipios_pa.parquet", "2022", "município"),
    ("censo_escolas_pa", DATA_INTERIM / "censo_escolas_pa.parquet", "NU_ANO_CENSO", "escola × ano"),
]


def main():
    inep = dicionario_inep()
    linhas = []
    for nome, arq, ano_col, gran in ARQUIVOS:
        for c, aus, anos in perfil(arq, ano_col):
            if (nome, c) in MANUAL:
                d, tipo, unid, fonte = MANUAL[(nome, c)]
                cat = ""
            elif nome == "censo_escolas_pa" or c in inep:
                d, tipo, cat = inep.get(c, ("(sem descrição no dicionário INEP)", "", ""))
                unid, fonte = ("contagem" if c.startswith("QT_") else "0/1" if c.startswith("IN_") else "código/categoria"), INEP_CENSO
            else:
                d, tipo, unid, fonte, cat = "(a documentar)", "", "", "", ""
            if nome == "painel_escola_ano" and c in inep and (nome, c) not in MANUAL:
                fonte = INEP_CENSO + " (ano t)"
            linhas.append([nome, c, d, tipo, unid, anos if nome != "ibge_municipios_pa" else "2022 (Censo) / ver nome",
                           gran, fonte, aus, cat])
    df = pd.DataFrame(linhas, columns=["arquivo", "variavel", "descricao", "tipo", "unidade", "anos_com_dado",
                                       "granularidade", "origem", "pct_ausente", "categorias"])
    TABLES.mkdir(parents=True, exist_ok=True)
    df.to_csv(TABLES / "dicionario_dados.csv", index=False)

    md = ["# Dicionário de dados", "",
          "Gerado por `python -m src.dicionario`. A versão completa, com as 474 variáveis do Censo Escolar e as "
          "descrições oficiais do INEP, está em `reports/tables/dicionario_dados.csv`.", "",
          "Recorte: Pará (CO_UF = 15). `% ausente` é calculado sobre todas as linhas do arquivo. Em indicadores do INEP, "
          "`--`/`***` (sem informação/sigilo) viram nulo.", "",
          "## Chaves de integração", "",
          "| Chave | Liga | Observação |", "|---|---|---|",
          "| `CO_ENTIDADE` + ano | Censo, rendimento, TDI, INSE, IDEB, painel | No INSE/IDEB a escola é `ID_ESCOLA` ou `CO_ESCOLA` (renomeados) |",
          "| `CO_MUNICIPIO` (7 dígitos) | Escola → IBGE | 144/144 municípios casam |",
          "| ano t → t+1 | painel | Features em t, desfecho em t+1 |", ""]
    for nome, arq, _, gran in ARQUIVOS:
        sub = df[df.arquivo == nome]
        if nome == "censo_escolas_pa":
            usados = set(sub.variavel) & {"TP_DEPENDENCIA", "TP_LOCALIZACAO", "TP_LOCALIZACAO_DIFERENCIADA",
                                          "TP_SITUACAO_FUNCIONAMENTO", "IN_AGUA_POTAVEL", "IN_ENERGIA_REDE_PUBLICA",
                                          "IN_ESGOTO_REDE_PUBLICA", "IN_BANHEIRO", "IN_BIBLIOTECA",
                                          "IN_LABORATORIO_INFORMATICA", "IN_INTERNET", "IN_QUADRA_ESPORTES",
                                          "IN_ALIMENTACAO", "IN_EDUCACAO_INDIGENA", "QT_MAT_BAS", "QT_MAT_FUND_AI",
                                          "QT_MAT_FUND_AF", "QT_MAT_MED", "QT_SALAS_UTILIZADAS", "QT_DOC_BAS",
                                          "QT_TUR_BAS", "QT_MAT_BAS_ND", "QT_MAT_BAS_BRANCA", "QT_MAT_BAS_PRETA",
                                          "QT_MAT_BAS_PARDA", "QT_MAT_BAS_AMARELA", "QT_MAT_BAS_INDIGENA",
                                          "IN_BANDA_LARGA", "QT_TRANSP_PUBLICO"}
            sub = sub[sub.variavel.isin(usados)]
            titulo = f"## `{nome}` ({gran}): variáveis usadas no projeto ({len(sub)} de {len(df[df.arquivo == nome])})"
        elif nome == "rendimento_pa":
            sub = sub[~sub.variavel.str.match(r"TX_.*_(FUN|MED)_\d+$")]
            titulo = (f"## `{nome}` ({gran})\n\nPadrão `TX_{{APROV|REPROV|ABAND}}_{{etapa}}`. Etapas por série "
                      "(`FUN_01`..`FUN_09`, `MED_01`..`MED_04`) omitidas aqui; ver CSV.")
        else:
            titulo = f"## `{nome}` ({gran})"
        md += [titulo, "", "| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |",
               "|---|---|---|---|---|---|"]
        for _, r in sub.iterrows():
            desc = r.descricao.replace("|", "/").replace("\n", " ")
            if r.categorias:
                desc += f" <br>_Categorias:_ {r.categorias.replace('|', '/')}"
            md.append(f"| `{r.variavel}` | {desc} | {r.unidade} | {r.anos_com_dado} | {r.pct_ausente} | {r.origem} |")
        md.append("")
    (ROOT / "docs" / "dicionario_dados.md").write_text("\n".join(md))
    print(f"{len(df)} variáveis; sem descrição: {(df.descricao.str.startswith('(')).sum()}")
    print(df[df.descricao.str.startswith("(")][["arquivo", "variavel"]].to_string())


if __name__ == "__main__":
    main()
