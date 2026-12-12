"""Indicadores municipais do IBGE (API SIDRA) para os municípios do Pará.

Uso: python -m src.ibge   ->  data/interim/ibge_municipios_pa.parquet (1 linha por município)

Variáveis (Censo 2022, exceto PIB):
  pop_2022, area_km2, densidade          tabela 4714
  pct_pop_rural                          tabela 9923 (situação do domicílio)
  pct_quilombola                         tabela 9578
  pct_indigena                           tabela 9718
  pct_alfabetizados_15mais               tabela 9542
  pib_{ano} (R$ mil), 2015–2023          tabela 5938
  raca_{cor}_5a19 (% da pop. 5–19 anos)  tabela 9606 (cor ou raça × idade), usada para ESTIMAR
                                         a composição racial das matrículas sem declaração
São atributos de CONTEXTO municipal: não descrevem a escola nem os estudantes.
"""
import time

import numpy as np
import pandas as pd
import requests

from src.config import CO_UF, DATA_INTERIM, DATA_RAW

SIDRA = "https://apisidra.ibge.gov.br/values"
LOC = f"n6/in n3 {CO_UF}"
CACHE = DATA_RAW / "ibge"


VULN_ROTULOS = ["T1 menor vuln.", "T2", "T3 maior vuln."]


def sidra(caminho: str, nome: str) -> pd.DataFrame:
    """Baixa uma consulta SIDRA (com cache em data/raw/ibge) e devolve DataFrame."""
    CACHE.mkdir(parents=True, exist_ok=True)
    arq = CACHE / f"{nome}.json"
    if not arq.exists():
        for tentativa in range(3):
            r = requests.get(f"{SIDRA}/{caminho}", timeout=120)
            if r.ok:
                arq.write_text(r.text)
                break
            time.sleep(5)
        r.raise_for_status()
    df = pd.read_json(arq)
    df.columns = df.iloc[0]
    df = df.iloc[1:]
    df["CO_MUNICIPIO"] = df["Município (Código)"].astype(int)
    df["valor"] = pd.to_numeric(df["Valor"], errors="coerce")  # '-', '...', 'X' -> NaN
    return df


def main():
    t = sidra(f"t/4714/{LOC}/v/93,6318,614/p/2022", "4714_pop_area")
    base = t.pivot(index="CO_MUNICIPIO", columns="Variável", values="valor")
    base = base.rename(columns={"População residente": "pop_2022",
                                "Área da unidade territorial": "area_km2",
                                "Densidade demográfica": "densidade"})
    nomes = t.drop_duplicates("CO_MUNICIPIO").set_index("CO_MUNICIPIO")["Município"]
    base.insert(0, "NO_MUNICIPIO_IBGE", nomes)

    t = sidra(f"t/9923/{LOC}/v/1000093/p/2022/c1/all", "9923_situacao")
    base["pct_pop_rural"] = t[t["Situação do domicílio"] == "Rural"].set_index("CO_MUNICIPIO").valor

    t = sidra(f"t/9578/{LOC}/v/4728/p/2022/c2661/all", "9578_quilombola")
    # '-' no SIDRA = zero absoluto (município sem população quilombola recenseada)
    base["pct_quilombola"] = t[t["Localização do domicílio"] == "Total"].set_index("CO_MUNICIPIO").valor
    base["pct_quilombola"] = base["pct_quilombola"].fillna(0)

    # v350 = contagem de pessoas indígenas; percentual calculado sobre a população residente
    t = sidra(f"t/9718/{LOC}/v/350/p/2022/c1714/all/c2661/all", "9718_indigena_n")
    t = t[(t["Localização do domicílio"] == "Total") & (t["Quesito de declaração indígena"] == "Total")]
    base["pct_indigena"] = (t.set_index("CO_MUNICIPIO").valor.fillna(0) / base.pop_2022 * 100).round(2)

    t = sidra(f"t/9542/{LOC}/v/1000950/p/2022/c59/all/c2/6794/c86/95251/c287/100362", "9542_alfabetizacao")
    base["pct_alfabetizados_15mais"] = t[t["Alfabetização"] == "Alfabetizadas"].set_index("CO_MUNICIPIO").valor

    t = sidra(f"t/5938/{LOC}/v/37/p/2015-2023", "5938_pib")
    pib = t.pivot(index="CO_MUNICIPIO", columns="Ano", values="valor")
    pib.columns = [f"pib_{a}" for a in pib.columns]
    base = base.join(pib)
    base["pib_per_capita_2022"] = (base.pib_2022 * 1000 / base.pop_2022).round(0)  # R$

    # Cor/raça da população em idade escolar (5–19 anos), por município.
    t = sidra(f"t/9606/{LOC}/v/93/p/2022/c86/2776,2777,2778,2779,2780/c2/6794/c287/93084,93085,93086",
              "9606_raca_5a19")
    cor = t.groupby(["CO_MUNICIPIO", "Cor ou raça"]).valor.sum().unstack().fillna(0)
    cor = cor.div(cor.sum(axis=1), axis=0) * 100
    cor.columns = [f"raca_{c.lower().replace('í', 'i')}_5a19" for c in cor.columns]
    base = base.join(cor.round(2))

    # Índice de vulnerabilidade municipal (usado nas Análises 2 e 3): média de z-scores de
    # −alfabetização, −log PIB per capita e % rural; tercis entre os 144 municípios.
    z = lambda s: (s - s.mean()) / s.std()
    base["vuln_mun_indice"] = (z(-base.pct_alfabetizados_15mais) + z(-np.log(base.pib_per_capita_2022))
                               + z(base.pct_pop_rural)) / 3
    base["vuln_mun"] = pd.qcut(base.vuln_mun_indice, 3, labels=VULN_ROTULOS).astype(str)

    base = base.reset_index()
    base.to_parquet(DATA_INTERIM / "ibge_municipios_pa.parquet", index=False)
    print(base.describe().T.round(2).to_string())
    print(f"{len(base)} municípios; nulos por coluna:\n{base.isna().sum()[base.isna().sum() > 0]}")


if __name__ == "__main__":
    main()
