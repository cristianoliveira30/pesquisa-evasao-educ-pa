"""Extrai, filtra (Pará) e padroniza os dados brutos em Parquet (data/interim/).

Uso:  python -m src.preparar                 (tudo)
      python -m src.preparar distorcao       (só uma etapa)

Saídas:
  data/interim/censo_escolas_pa.parquet   Censo Escolar, todas as colunas, 1 linha por escola-ano
  data/interim/rendimento_pa.parquet      Taxas de aprovação/reprovação/abandono por escola-ano
  data/interim/distorcao_pa.parquet       Taxa de distorção idade-série por escola-ano
  data/interim/inse_pa.parquet            INSE por escola (SAEB 2019, 2021, 2023)
  data/interim/rendimento_amazonia_legal.parquet  Rendimento EF-AF/EM, 9 UFs da Amazônia Legal (etapa "amazonia")
  data/interim/aband_em_estadual_uf_2021_2024.parquet  Abandono EM estadual por UF, 2021–2024 (etapa "ufs")
  data/interim/ideb_pa.parquet            IDEB por escola × etapa × edição (2015–2025, anos ímpares)
"""
import io
import tempfile
import zipfile
from pathlib import Path

import duckdb
import pandas as pd

from src.config import ANOS, CO_UF, DATA_INTERIM, DATA_RAW, UF

# Ordem fixa das etapas nas planilhas do INEP (igual em todos os anos verificados).
ETAPAS_REND = ["FUN", "FUN_AI", "FUN_AF"] + [f"FUN_{i:02d}" for i in range(1, 10)] + \
              ["MED"] + [f"MED_{i:02d}" for i in range(1, 5)] + ["MED_NS"]          # 18
ETAPAS_TDI = ["FUN", "FUN_AI", "FUN_AF"] + [f"FUN_{i:02d}" for i in range(1, 10)] + \
             ["MED"] + [f"MED_{i:02d}" for i in range(1, 5)]                         # 17
ID_COLS = ["NU_ANO_CENSO", "NO_REGIAO", "SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO",
           "CO_ENTIDADE", "NO_ENTIDADE", "NO_LOCALIZACAO", "NO_DEPENDENCIA"]


def _zip_unico(base: str, ano: int) -> Path:
    achados = [p for p in (DATA_RAW / base).glob("*.zip") if str(ano) in p.name]
    assert len(achados) == 1, f"{base} {ano}: esperado 1 zip, achei {achados}"
    return achados[0]


# ---------------------------------------------------------------- Censo Escolar
def censo(con: duckdb.DuckDBPyConnection) -> None:
    partes = []
    with tempfile.TemporaryDirectory() as tmp:
        for ano in ANOS:
            z = zipfile.ZipFile(_zip_unico("censo_escolar", ano))
            nome = next(n for n in z.namelist()
                        if n.lower().endswith(f"microdados_ed_basica_{ano}.csv"))
            csv = z.extract(nome, tmp)
            out = Path(tmp) / f"censo_{ano}.parquet"
            con.execute(f"""
                COPY (SELECT * FROM read_csv('{csv}', delim=';', header=true,
                                             encoding='latin-1', all_varchar=true)
                      WHERE CO_UF = '{CO_UF}')
                TO '{out}' (FORMAT parquet)""")
            Path(csv).unlink()
            n = con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0]
            print(f"censo {ano}: {n} escolas no {UF}")
            partes.append(str(out))
        # union_by_name: colunas que só existem em alguns anos viram NULL nos demais.
        con.execute(f"""
            COPY (SELECT * FROM read_parquet({partes}, union_by_name=true))
            TO '{DATA_INTERIM / "censo_escolas_pa.parquet"}' (FORMAT parquet)""")


# ---------------------------------------------------------- Indicadores (xlsx)
def _ler_planilha(base: str, ano: int, n_dados: int) -> pd.DataFrame:
    z = zipfile.ZipFile(_zip_unico(base, ano))
    nome = next(n for n in z.namelist() if n.lower().endswith(".xlsx"))
    bruto = pd.read_excel(io.BytesIO(z.read(nome)), header=None, dtype=str, engine="calamine")
    # Linha de cabeçalho = a que contém o código CO_ENTIDADE (posição varia por ano).
    lin = bruto.index[bruto.eq("CO_ENTIDADE").any(axis=1)][0]
    df = bruto.iloc[lin + 1:].dropna(how="all")
    cab = bruto.iloc[lin]
    # descarta colunas vazias e CO_UF (só existe na planilha de distorção de 2015)
    df = df.loc[:, cab.notna() & (cab != "CO_UF")]
    esperado = len(ID_COLS) + n_dados
    assert df.shape[1] == esperado, f"{base} {ano}: {df.shape[1]} colunas, esperado {esperado}"
    return df


def rendimento() -> None:
    cols = ID_COLS + [f"TX_{m}_{e}" for m in ("APROV", "REPROV", "ABAND") for e in ETAPAS_REND]
    dfs = []
    for ano in ANOS:
        df = _ler_planilha("rendimento", ano, 3 * len(ETAPAS_REND))
        df.columns = cols
        df = df[df["SG_UF"] == UF]
        print(f"rendimento {ano}: {len(df)} escolas no {UF}")
        dfs.append(df)
    _salvar(pd.concat(dfs), cols[len(ID_COLS):], "rendimento_pa.parquet")


def distorcao() -> None:
    cols = ID_COLS + [f"TDI_{e}" for e in ETAPAS_TDI]
    dfs = []
    for ano in ANOS:
        df = _ler_planilha("distorcao", ano, len(ETAPAS_TDI))
        df.columns = cols
        df = df[df["SG_UF"] == UF]
        print(f"distorcao {ano}: {len(df)} escolas no {UF}")
        dfs.append(df)
    _salvar(pd.concat(dfs), cols[len(ID_COLS):], "distorcao_pa.parquet")


def inse() -> None:
    """INSE por escola (SAEB 2019, 2021, 2023). Nomes de colunas mudaram em 2021: padronizados."""
    ren = {"CO_ESCOLA": "CO_ENTIDADE", "ID_ESCOLA": "CO_ENTIDADE",
           "INSE_VALOR_ABSOLUTO": "INSE_VALOR", "MEDIA_INSE": "INSE_VALOR"}
    dfs = []
    for f in sorted((DATA_RAW / "inse").glob("*.xlsx")):
        ano = int(f.name.split("_")[1])
        df = pd.read_excel(f, engine="calamine", dtype=str).rename(columns=ren)
        df = df[df["CO_UF"] == str(CO_UF)]
        df["NU_ANO_SAEB"] = ano
        cols = ["NU_ANO_SAEB", "CO_ENTIDADE", "QTD_ALUNOS_INSE", "INSE_VALOR", "INSE_CLASSIFICACAO"] + \
               [c for c in df.columns if c.startswith("PC_NIVEL_")]
        print(f"inse {ano}: {len(df)} escolas no {UF}")
        dfs.append(df[cols])
    df = pd.concat(dfs)
    num = [c for c in df.columns if c not in ("NU_ANO_SAEB", "INSE_CLASSIFICACAO")]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")
    df["CO_ENTIDADE"] = df["CO_ENTIDADE"].astype("int64")
    df.to_parquet(DATA_INTERIM / "inse_pa.parquet", index=False)


UFS_AMAZONIA_LEGAL = ["AC", "AM", "AP", "MA", "MT", "PA", "RO", "RR", "TO"]


def amazonia() -> None:
    """Rendimento por escola nos 9 estados da Amazônia Legal (para a comparação regional da Análise 2).
    Mantém só identificação + taxas de EF-AF e EM; o MA conta inteiro (parte do estado fica fora da AL)."""
    cols = ID_COLS + [f"TX_{m}_{e}" for m in ("APROV", "REPROV", "ABAND") for e in ETAPAS_REND]
    manter = ID_COLS + [f"TX_{m}_{e}" for m in ("APROV", "REPROV", "ABAND") for e in ("FUN_AF", "MED")]
    dfs = []
    for ano in ANOS:
        df = _ler_planilha("rendimento", ano, 3 * len(ETAPAS_REND))
        df.columns = cols
        df = df[df["SG_UF"].isin(UFS_AMAZONIA_LEGAL)][manter]
        print(f"amazonia {ano}: {len(df)} escolas")
        dfs.append(df)
    _salvar(pd.concat(dfs), manter[len(ID_COLS):], "rendimento_amazonia_legal.parquet")


def ufs() -> None:
    """Abandono no EM da rede estadual por UF, 2021–2024 (comparação nacional do relatório 01a):
    média das escolas e % de escolas com abandono zero."""
    cols = ID_COLS + [f"TX_{m}_{e}" for m in ("APROV", "REPROV", "ABAND") for e in ETAPAS_REND]
    linhas = []
    for ano in range(2021, 2025):
        df = _ler_planilha("rendimento", ano, 3 * len(ETAPAS_REND))
        df.columns = cols
        df["TX_ABAND_MED"] = pd.to_numeric(df["TX_ABAND_MED"], errors="coerce")
        df = df[(df["NO_DEPENDENCIA"] == "Estadual") & df["TX_ABAND_MED"].notna()]
        g = df.groupby("SG_UF")["TX_ABAND_MED"]
        linhas.append(pd.DataFrame({"media": g.mean().round(1), "pct_zero": (100 * g.apply(lambda x: (x == 0).mean())).round(1),
                                    "ano": ano}).reset_index())
        print(f"ufs {ano}: {len(df)} escolas estaduais com EM")
    pd.concat(linhas, ignore_index=True).to_parquet(DATA_INTERIM / "aband_em_estadual_uf_2021_2024.parquet", index=False)


def ideb() -> None:
    """IDEB por escola (série 2005–2025 no arquivo de 2025) -> formato longo escola × etapa × edição (PA, 2015+)."""
    import re
    medidas = {"VL_OBSERVADO": "ideb", "VL_NOTA_MEDIA": "nota_saeb_media", "VL_NOTA_MATEMATICA": "nota_mat",
               "VL_NOTA_PORTUGUES": "nota_port", "VL_INDICADOR_REND": "indicador_rend", "VL_PROJECAO": "meta"}
    dfs = []
    for etapa, rot in [("anos_iniciais", "EF-AI"), ("anos_finais", "EF-AF"), ("ensino_medio", "EM")]:
        z = zipfile.ZipFile(next((DATA_RAW / f"ideb_{etapa}").glob("*.zip")))
        nome = next(n for n in z.namelist() if n.endswith(".xlsx"))
        bruto = pd.read_excel(io.BytesIO(z.read(nome)), header=None, dtype=str, engine="calamine")
        lin = bruto.index[bruto.eq("ID_ESCOLA").any(axis=1)][0]
        df = bruto.iloc[lin + 1:].set_axis(bruto.iloc[lin], axis=1)
        df = df.loc[:, df.columns.notna()]
        df = df[df["SG_UF"] == UF]
        longo = []
        for col in df.columns:
            m = re.fullmatch(r"(VL_[A-Z_]+?)_(20\d\d)", col)
            if m and m.group(1) in medidas and int(m.group(2)) >= 2015:
                longo.append(pd.DataFrame({"CO_ENTIDADE": df["ID_ESCOLA"], "REDE": df["REDE"], "etapa": rot,
                                           "ano": int(m.group(2)), "medida": medidas[m.group(1)], "valor": df[col]}))
        d = pd.concat(longo)
        d["valor"] = pd.to_numeric(d["valor"], errors="coerce")  # '-' e '***' -> NULL
        d = d.pivot_table(index=["CO_ENTIDADE", "REDE", "etapa", "ano"], columns="medida", values="valor").reset_index()
        print(f"ideb {rot}: {d.CO_ENTIDADE.nunique()} escolas no {UF}, {d.ideb.notna().sum()} escola-edição com IDEB")
        dfs.append(d)
    df = pd.concat(dfs)
    df["CO_ENTIDADE"] = df["CO_ENTIDADE"].astype("int64")
    df.to_parquet(DATA_INTERIM / "ideb_pa.parquet", index=False)


def _salvar(df: pd.DataFrame, num_cols: list[str], arquivo: str) -> None:
    # '--' e '***' = sem informação / sigilo no INEP -> NULL
    df[num_cols] = df[num_cols].apply(pd.to_numeric, errors="coerce")
    for c in ("NU_ANO_CENSO", "CO_MUNICIPIO", "CO_ENTIDADE"):
        df[c] = df[c].astype(float).astype("int64")
    df.to_parquet(DATA_INTERIM / arquivo, index=False)


if __name__ == "__main__":
    import sys
    DATA_INTERIM.mkdir(parents=True, exist_ok=True)
    etapas = sys.argv[1:] or ["censo", "rendimento", "distorcao", "inse", "ideb"]
    if "censo" in etapas:
        censo(duckdb.connect())
    if "rendimento" in etapas:
        rendimento()
    if "distorcao" in etapas:
        distorcao()
    if "inse" in etapas:
        inse()
    if "ideb" in etapas:
        ideb()
    if "amazonia" in etapas:
        amazonia()
    if "ufs" in etapas:
        ufs()
