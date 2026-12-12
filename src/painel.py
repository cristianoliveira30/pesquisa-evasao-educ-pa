"""Painel escola-ano para modelagem: features em t, desfecho (abandono) em t+1.

Uso: python -m src.painel  ->  data/processed/painel_escola_ano.parquet

Uma linha por (escola, t) com:
  - identificação e grupos (rede, localização, localização diferenciada harmonizada, município);
  - rendimento e distorção do ano t (histórico da escola, disponível no momento da previsão);
  - desfecho: taxa de abandono EF-AF e EM em t+1 (ano_desfecho);
  - marcações de períodos atípicos:
      periodo_desfecho  'normal' | 'pandemia' | 'regime_novo'
      flag_pandemia_desfecho / flag_pandemia_features  (t+1 ou t em 2020–21)
      flag_regime_novo  rede estadual com t+1 >= 2023 (progressão continuada)
  - em_V1 / em_V2 / em_V3: pertence a cada versão do experimento.
Ainda sem o limiar de "alto risco" (a definir) e sem seleção final de features (Análise 3).
Contexto municipal do IBGE entra por CO_MUNICIPIO (ver src/ibge.py).
"""
import duckdb

from src.config import (ANOS_DESFECHO, ANOS_PANDEMIA, ANOS_REGIME_NOVO, DATA_INTERIM,
                        DATA_PROCESSED, ROTULO_PRIVADA)

I = DATA_INTERIM
L = lambda xs: ",".join(map(str, xs))

# Variáveis de infraestrutura/porte presentes em todos os anos (ver relatório 01, seção 3).
INFRA = ["IN_AGUA_POTAVEL", "IN_ENERGIA_REDE_PUBLICA", "IN_ESGOTO_REDE_PUBLICA", "IN_BANHEIRO",
         "IN_BIBLIOTECA", "IN_LABORATORIO_INFORMATICA", "IN_INTERNET", "IN_QUADRA_ESPORTES",
         "IN_ALIMENTACAO", "IN_EDUCACAO_INDIGENA"]
QT = ["QT_MAT_BAS", "QT_MAT_FUND_AI", "QT_MAT_FUND_AF", "QT_MAT_MED", "QT_SALAS_UTILIZADAS",
      "QT_DOC_BAS", "QT_TUR_BAS", "QT_MAT_BAS_ND"]


def main():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    saida = DATA_PROCESSED / "painel_escola_ano.parquet"
    versoes = ", ".join(f"(r1.ano IN ({L(a)})) AS em_{k.split('_')[0]}" for k, a in ANOS_DESFECHO.items())
    duckdb.connect().execute(f"""
    COPY (
      WITH c AS (
        SELECT NU_ANO_CENSO::INT ano, CO_ENTIDADE::BIGINT escola, CO_MUNICIPIO::BIGINT CO_MUNICIPIO,
          CASE TP_DEPENDENCIA WHEN '1' THEN 'Federal' WHEN '2' THEN 'Estadual'
               WHEN '3' THEN 'Municipal' WHEN '4' THEN '{ROTULO_PRIVADA}' END dependencia,
          CASE TP_LOCALIZACAO WHEN '1' THEN 'Urbana' WHEN '2' THEN 'Rural' END localizacao,
          CASE TP_LOCALIZACAO_DIFERENCIADA WHEN '2' THEN 'Terra indígena' WHEN '5' THEN 'Terra indígena'
               WHEN '3' THEN 'Quilombola' WHEN '6' THEN 'Quilombola' WHEN '1' THEN 'Assentamento' WHEN '8' THEN 'Comunidade tradicional (2023+)'
               WHEN '0' THEN 'Nenhuma' WHEN '4' THEN 'Nenhuma' ELSE 'Não informado' END loc_diferenciada,
          {", ".join(f"TRY_CAST({v} AS TINYINT) {v}" for v in INFRA)},
          {", ".join(f"TRY_CAST({v} AS INT) {v}" for v in QT)}
        FROM '{I / "censo_escolas_pa.parquet"}'
        WHERE TP_SITUACAO_FUNCIONAMENTO = '1'
      ),
      r AS (SELECT NU_ANO_CENSO ano, CO_ENTIDADE escola, * EXCLUDE (NU_ANO_CENSO, CO_ENTIDADE,
              NO_REGIAO, SG_UF, CO_MUNICIPIO, NO_MUNICIPIO, NO_ENTIDADE, NO_LOCALIZACAO, NO_DEPENDENCIA)
            FROM '{I / "rendimento_pa.parquet"}'),
      d AS (SELECT NU_ANO_CENSO ano, CO_ENTIDADE escola, TDI_FUN_AF, TDI_MED
            FROM '{I / "distorcao_pa.parquet"}')
      SELECT c.*,
        -- histórico do ano t (prefixo t_)
        r.TX_APROV_FUN_AF t_aprov_af, r.TX_REPROV_FUN_AF t_reprov_af, r.TX_ABAND_FUN_AF t_aband_af,
        r.TX_APROV_MED t_aprov_em, r.TX_REPROV_MED t_reprov_em, r.TX_ABAND_MED t_aband_em,
        d.TDI_FUN_AF t_tdi_af, d.TDI_MED t_tdi_em,
        -- desfecho t+1
        r1.ano ano_desfecho, r1.TX_ABAND_FUN_AF y_aband_af, r1.TX_ABAND_MED y_aband_em,
        CASE WHEN r1.ano IN ({L(ANOS_PANDEMIA)}) THEN 'pandemia'
             WHEN r1.ano IN ({L(ANOS_REGIME_NOVO)}) THEN 'regime_novo' ELSE 'normal' END periodo_desfecho,
        r1.ano IN ({L(ANOS_PANDEMIA)}) flag_pandemia_desfecho,
        c.ano IN ({L(ANOS_PANDEMIA)}) flag_pandemia_features,
        (c.dependencia = 'Estadual' AND r1.ano IN ({L(ANOS_REGIME_NOVO)})) flag_regime_novo,
        {versoes}
      FROM c
      LEFT JOIN r USING (ano, escola)
      LEFT JOIN d USING (ano, escola)
      JOIN r r1 ON r1.escola = c.escola AND r1.ano = c.ano + 1
      WHERE r1.TX_ABAND_FUN_AF IS NOT NULL OR r1.TX_ABAND_MED IS NOT NULL
      ORDER BY c.ano, c.escola
    ) TO '{saida}' (FORMAT parquet)""")
    con = duckdb.connect()
    print(con.sql(f"""SELECT ano_desfecho, periodo_desfecho, count(*) n, count(y_aband_af) n_af, count(y_aband_em) n_em,
        sum(flag_regime_novo::INT) regime_novo, sum(flag_pandemia_features::INT) feat_pandemia,
        bool_or(em_V1) V1, bool_or(em_V2) V2, bool_or(em_V3) V3
        FROM '{saida}' GROUP BY 1,2 ORDER BY 1"""))
    print(saida)


if __name__ == "__main__":
    main()
