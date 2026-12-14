# Dicionário de dados

Gerado por `python -m src.dicionario`. A versão completa, com as 474 variáveis do Censo Escolar e as descrições oficiais do INEP, está em `reports/tables/dicionario_dados.csv`.

Recorte: Pará (CO_UF = 15). `% ausente` é calculado sobre todas as linhas do arquivo. Em indicadores do INEP, `--`/`***` (sem informação/sigilo) viram nulo.

## Chaves de integração

| Chave | Liga | Observação |
|---|---|---|
| `CO_ENTIDADE` + ano | Censo, rendimento, TDI, INSE, IDEB, painel | No INSE/IDEB a escola é `ID_ESCOLA` ou `CO_ESCOLA` (renomeados) |
| `CO_MUNICIPIO` (7 dígitos) | Escola → IBGE | 144/144 municípios casam |
| ano t → t+1 | painel | Features em t, desfecho em t+1 |

## `painel_escola_ano` (escola × ano t (desfecho t+1))

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `ano` | Ano t das features (ano do Censo) | ano | 2015–2023 | 0.0 | Derivada neste projeto |
| `escola` | Código INEP da escola (CO_ENTIDADE) | código | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `CO_MUNICIPIO` | Código IBGE do município (7 dígitos) | código | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `dependencia` | Rede: Federal, Estadual, Municipal, Particular/Privada | – | 2015–2023 | 0.0 | Derivada de TP_DEPENDENCIA (Censo) |
| `localizacao` | Localização: Urbana ou Rural | – | 2015–2023 | 0.0 | Derivada de TP_LOCALIZACAO (Censo) |
| `loc_diferenciada` | Localização diferenciada harmonizada: Nenhuma, Assentamento, Terra indígena, Quilombola, Comunidade tradicional (código 8, criado em 2023). Códigos 2012–2018 recodificados (4→Nenhuma, 5→Terra indígena, 6→Quilombola) | – | 2015–2023 | 0.0 | Derivada de TP_LOCALIZACAO_DIFERENCIADA (Censo) |
| `IN_AGUA_POTAVEL` | Fornece água potável para o consumo humano <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_ENERGIA_REDE_PUBLICA` | Abastecimento de energia elétrica - Rede pública <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_ESGOTO_REDE_PUBLICA` | Esgoto sanitário - Rede pública <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_BANHEIRO` | Dependências físicas existentes e utilizadas na escola - Banheiro <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_BIBLIOTECA` | Dependências físicas existentes e utilizadas na escola - Biblioteca <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_LABORATORIO_INFORMATICA` | Dependências físicas existentes e utilizadas na escola - Laboratório de informática <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_INTERNET` | Acesso à Internet <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_QUADRA_ESPORTES` | Dependências físicas existentes e utilizadas na escola - Quadra de esportes coberta ou descoberta <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_ALIMENTACAO` | Alimentação escolar para os alunos - PNAE/FNDE <br>_Categorias:_ 0 - Não oferece; 1 - Oferece | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `IN_EDUCACAO_INDIGENA` | Escola Indígena <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_MAT_BAS` | Número de Matrículas da Educação Básica | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_MAT_FUND_AI` | Número de Matrículas do Ensino Fundamental - Anos Iniciais | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_MAT_FUND_AF` | Número de Matrículas do Ensino Fundamental - Anos Finais | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_MAT_MED` | Número de Matrículas do Ensino Médio | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_SALAS_UTILIZADAS` | Número de salas de aula utilizadas na escola (dentro e fora do prédio) | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_DOC_BAS` | Número de Docentes da Educação Básica | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_TUR_BAS` | Número de Turmas de Educação Básica | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `QT_MAT_BAS_ND` | Número de Matrículas da Educação Básica - Cor/Raça Não Declarada | contagem | 2015–2023 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) (ano t) |
| `t_aprov_af` | Taxa de aprovação EF-AF no ano t | % | 2015–2023 | 12.2 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `t_reprov_af` | Taxa de reprovação EF-AF no ano t | % | 2015–2023 | 12.2 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `t_aband_af` | Taxa de abandono EF-AF no ano t (histórico) | % | 2015–2023 | 12.2 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `t_aprov_em` | Taxa de aprovação EM no ano t | % | 2015–2023 | 80.5 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `t_reprov_em` | Taxa de reprovação EM no ano t | % | 2015–2023 | 80.5 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `t_aband_em` | Taxa de abandono EM no ano t (histórico) | % | 2015–2023 | 80.5 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `t_tdi_af` | Distorção idade-série EF-AF no ano t | % | 2015–2023 | 12.1 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `t_tdi_em` | Distorção idade-série EM no ano t | % | 2015–2023 | 80.6 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `ano_desfecho` | Ano do desfecho (t+1) | ano | 2015–2023 | 0.0 | Derivada neste projeto |
| `y_aband_af` | DESFECHO: taxa de abandono EF-AF em t+1 | % | 2015–2023 | 8.9 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `y_aband_em` | DESFECHO: taxa de abandono EM em t+1 | % | 2015–2023 | 80.2 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `periodo_desfecho` | Período do desfecho: normal, pandemia (2020–21), regime_novo (2023–24) | – | 2015–2023 | 0.0 | Derivada neste projeto |
| `flag_pandemia_desfecho` | Desfecho em 2020–21 | – | 2015–2023 | 0.0 | Derivada neste projeto |
| `flag_pandemia_features` | Features do ano t em 2020–21 | – | 2015–2023 | 0.0 | Derivada neste projeto |
| `flag_regime_novo` | Rede estadual com desfecho em 2023–24 (progressão continuada) | – | 2015–2023 | 0.0 | Derivada neste projeto |
| `em_V1` | Pertence à versão V1_normal (desfechos 2016–19, 2022) | – | 2015–2023 | 0.0 | Derivada neste projeto |
| `em_V2` | Pertence à versão V2_com_regime_novo (V1 + 2023–24) | – | 2015–2023 | 0.0 | Derivada neste projeto |
| `em_V3` | Pertence à versão V3_completa (2016–2024) | – | 2015–2023 | 0.0 | Derivada neste projeto |

## `rendimento_pa` (escola × ano)

Padrão `TX_{APROV|REPROV|ABAND}_{etapa}`. Etapas por série (`FUN_01`..`FUN_09`, `MED_01`..`MED_04`) omitidas aqui; ver CSV.

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `NU_ANO_CENSO` | Ano de referência | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `NO_REGIAO` | Região | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `SG_UF` | UF | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `CO_MUNICIPIO` | Código IBGE do município | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `NO_MUNICIPIO` | Nome do município | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `CO_ENTIDADE` | Código INEP da escola | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `NO_ENTIDADE` | Nome da escola | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `NO_LOCALIZACAO` | Localização (Urbana/Rural) | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `NO_DEPENDENCIA` | Rede ('Particular' em 2015, 'Privada' 2016+) | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_APROV_FUN` | Taxa de aprovação, EF total | % | 2015–2024 | 4.4 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_APROV_FUN_AI` | Taxa de aprovação, EF Anos Iniciais | % | 2015–2024 | 10.4 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_APROV_FUN_AF` | Taxa de aprovação, EF Anos Finais | % | 2015–2024 | 59.8 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_APROV_MED` | Taxa de aprovação, Ensino Médio | % | 2015–2024 | 91.1 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_APROV_MED_NS` | Taxa de aprovação, EM não seriado | % | 2015–2024 | 99.9 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_REPROV_FUN` | Taxa de reprovação, EF total | % | 2015–2024 | 4.4 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_REPROV_FUN_AI` | Taxa de reprovação, EF Anos Iniciais | % | 2015–2024 | 10.4 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_REPROV_FUN_AF` | Taxa de reprovação, EF Anos Finais | % | 2015–2024 | 59.8 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_REPROV_MED` | Taxa de reprovação, Ensino Médio | % | 2015–2024 | 91.1 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_REPROV_MED_NS` | Taxa de reprovação, EM não seriado | % | 2015–2024 | 99.9 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_ABAND_FUN` | Taxa de abandono, EF total | % | 2015–2024 | 4.4 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_ABAND_FUN_AI` | Taxa de abandono, EF Anos Iniciais | % | 2015–2024 | 10.4 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_ABAND_FUN_AF` | Taxa de abandono, EF Anos Finais | % | 2015–2024 | 59.8 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_ABAND_MED` | Taxa de abandono, Ensino Médio | % | 2015–2024 | 91.1 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |
| `TX_ABAND_MED_NS` | Taxa de abandono, EM não seriado | % | 2015–2024 | 99.9 | INEP, Indicadores Educacionais: Taxas de Rendimento por escola |

## `distorcao_pa` (escola × ano)

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `NU_ANO_CENSO` | Ano de referência | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `NO_REGIAO` | Região | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `SG_UF` | UF | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `CO_MUNICIPIO` | Código IBGE do município | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `NO_MUNICIPIO` | Nome do município | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `CO_ENTIDADE` | Código INEP da escola | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `NO_ENTIDADE` | Nome da escola | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `NO_LOCALIZACAO` | Localização (Urbana/Rural) | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `NO_DEPENDENCIA` | Rede ('Particular' em 2015, 'Privada' 2016+) | – | 2015–2024 | 0.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN` | Taxa de distorção idade-série, EF total | % | 2015–2024 | 4.8 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_AI` | Taxa de distorção idade-série, EF Anos Iniciais | % | 2015–2024 | 10.8 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_AF` | Taxa de distorção idade-série, EF Anos Finais | % | 2015–2024 | 60.0 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_01` | Taxa de distorção idade-série, 1º ano do EF | % | 2015–2024 | 17.1 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_02` | Taxa de distorção idade-série, 2º ano do EF | % | 2015–2024 | 16.7 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_03` | Taxa de distorção idade-série, 3º ano do EF | % | 2015–2024 | 15.7 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_04` | Taxa de distorção idade-série, 4º ano do EF | % | 2015–2024 | 16.4 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_05` | Taxa de distorção idade-série, 5º ano do EF | % | 2015–2024 | 17.5 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_06` | Taxa de distorção idade-série, 6º ano do EF | % | 2015–2024 | 61.3 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_07` | Taxa de distorção idade-série, 7º ano do EF | % | 2015–2024 | 62.2 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_08` | Taxa de distorção idade-série, 8º ano do EF | % | 2015–2024 | 63.4 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_FUN_09` | Taxa de distorção idade-série, 9º ano do EF | % | 2015–2024 | 64.7 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_MED` | Taxa de distorção idade-série, Ensino Médio | % | 2015–2024 | 91.1 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_MED_01` | Taxa de distorção idade-série, 1ª série do EM | % | 2015–2024 | 91.4 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_MED_02` | Taxa de distorção idade-série, 2ª série do EM | % | 2015–2024 | 91.5 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_MED_03` | Taxa de distorção idade-série, 3ª série do EM | % | 2015–2024 | 91.6 | INEP, Indicadores Educacionais: Distorção idade-série por escola |
| `TDI_MED_04` | Taxa de distorção idade-série, 4ª série do EM | % | 2015–2024 | 99.8 | INEP, Indicadores Educacionais: Distorção idade-série por escola |

## `inse_pa` (escola × edição SAEB)

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `NU_ANO_SAEB` | Edição do SAEB | ano | 2019, 2021, 2023 | 0.0 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `CO_ENTIDADE` | Código INEP da escola | código | 2019, 2021, 2023 | 0.0 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `QTD_ALUNOS_INSE` | Nº de alunos com questionário válido para o INSE | alunos | 2019, 2021, 2023 | 0.0 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `INSE_VALOR` | INSE médio da escola (2019: INSE_VALOR_ABSOLUTO; 2021+: MEDIA_INSE) | escala INSE | 2019, 2021, 2023 | 0.0 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `INSE_CLASSIFICACAO` | Nível do INSE (I a VIII) | – | 2019, 2021, 2023 | 0.0 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_1` | % de alunos no nível 1 do INSE | % | 2019, 2021, 2023 | 0.1 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_2` | % de alunos no nível 2 do INSE | % | 2019, 2021, 2023 | 0.1 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_3` | % de alunos no nível 3 do INSE | % | 2019, 2021, 2023 | 1.0 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_4` | % de alunos no nível 4 do INSE | % | 2019, 2021, 2023 | 2.7 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_5` | % de alunos no nível 5 do INSE | % | 2019, 2021, 2023 | 6.2 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_6` | % de alunos no nível 6 do INSE | % | 2019, 2021, 2023 | 11.5 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_7` | % de alunos no nível 7 do INSE | % | 2019, 2021, 2023 | 16.4 | INEP, Indicador de Nível Socioeconômico (SAEB) |
| `PC_NIVEL_8` | % de alunos no nível 8 do INSE | % | 2019, 2021, 2023 | 29.8 | INEP, Indicador de Nível Socioeconômico (SAEB) |

## `ideb_pa` (escola × etapa × edição)

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `CO_ENTIDADE` | Código INEP da escola | código | 2015, 2017, 2019, 2021, 2023, 2025 | 0.0 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `REDE` | Rede informada no IDEB | – | 2015, 2017, 2019, 2021, 2023, 2025 | 0.0 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `etapa` | Etapa: EF-AI, EF-AF, EM | – | 2015, 2017, 2019, 2021, 2023, 2025 | 0.0 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `ano` | Edição do IDEB (anos ímpares) | ano | 2015, 2017, 2019, 2021, 2023, 2025 | 0.0 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `ideb` | IDEB observado (VL_OBSERVADO) = nota padronizada × indicador de rendimento | 0–10 | 2015, 2017, 2019, 2021, 2023, 2025 | 31.5 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `indicador_rend` | Indicador de rendimento P (média harmônica das aprovações) | 0–1 | 2015, 2017, 2019, 2021, 2023, 2025 | 13.3 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `meta` | Meta projetada do IDEB (VL_PROJECAO) | 0–10 | 2015, 2017, 2019, 2021 | 40.7 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `nota_mat` | Proficiência média em Matemática (SAEB) | escala SAEB | 2017, 2019, 2021, 2023, 2025 | 41.8 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `nota_port` | Proficiência média em Língua Portuguesa (SAEB) | escala SAEB | 2017, 2019, 2021, 2023, 2025 | 41.8 | INEP, IDEB por escola (divulgação 2025, série histórica) |
| `nota_saeb_media` | Nota média padronizada SAEB (VL_NOTA_MEDIA) | 0–10 | 2015, 2017, 2019, 2021, 2023, 2025 | 31.5 | INEP, IDEB por escola (divulgação 2025, série histórica) |

## `ibge_municipios_pa` (município)

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `CO_MUNICIPIO` | Código IBGE do município | código | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `NO_MUNICIPIO_IBGE` | Nome do município | – | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `densidade` | Densidade demográfica (tabela 4714) | hab/km² | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pop_2022` | População residente, Censo 2022 (tabela 4714) | pessoas | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `area_km2` | Área territorial (tabela 4714) | km² | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pct_pop_rural` | % da população em domicílio rural (tabela 9923) | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pct_quilombola` | % de pessoas quilombolas (tabela 9578; '-' = 0) | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pct_indigena` | % de pessoas indígenas sobre a pop. residente (tabela 9718) | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pct_alfabetizados_15mais` | % alfabetizados, 15 anos ou mais (tabela 9542) | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2015` | PIB municipal a preços correntes, 2015 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2016` | PIB municipal a preços correntes, 2016 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2017` | PIB municipal a preços correntes, 2017 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2018` | PIB municipal a preços correntes, 2018 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2019` | PIB municipal a preços correntes, 2019 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2020` | PIB municipal a preços correntes, 2020 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2021` | PIB municipal a preços correntes, 2021 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2022` | PIB municipal a preços correntes, 2022 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_2023` | PIB municipal a preços correntes, 2023 (tabela 5938) | R$ mil | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `pib_per_capita_2022` | PIB 2022 / população 2022 | R$ | 2022 (Censo) / ver nome | 0.0 | Derivada neste projeto (IBGE 5938 e 4714) |
| `raca_amarela_5a19` | % de cor/raça amarela na população de 5–19 anos, Censo 2022 (tabela 9606). Usado para estimar a composição das matrículas sem declaração | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `raca_branca_5a19` | % de cor/raça branca na população de 5–19 anos, Censo 2022 (tabela 9606). Usado para estimar a composição das matrículas sem declaração | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `raca_indigena_5a19` | % de cor/raça indigena na população de 5–19 anos, Censo 2022 (tabela 9606). Usado para estimar a composição das matrículas sem declaração | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `raca_parda_5a19` | % de cor/raça parda na população de 5–19 anos, Censo 2022 (tabela 9606). Usado para estimar a composição das matrículas sem declaração | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `raca_preta_5a19` | % de cor/raça preta na população de 5–19 anos, Censo 2022 (tabela 9606). Usado para estimar a composição das matrículas sem declaração | % | 2022 (Censo) / ver nome | 0.0 | IBGE, API SIDRA |
| `vuln_mun_indice` | Índice de vulnerabilidade municipal: média dos z-scores de % rural, −alfabetização e −log(PIB per capita) | desvios-padrão | 2022 (Censo) / ver nome | 0.0 | Derivada neste projeto |
| `vuln_mun` | Tercil do índice de vulnerabilidade (T1 menor … T3 maior) | categoria | 2022 (Censo) / ver nome | 0.0 | Derivada neste projeto |

## `censo_escolas_pa` (escola × ano): variáveis usadas no projeto (29 de 474)

| Variável | Descrição | Unidade | Anos com dado | % ausente | Origem |
|---|---|---|---|---|---|
| `TP_DEPENDENCIA` | Dependência Administrativa <br>_Categorias:_ 1 - Federal; 2 - Estadual; 3 - Municipal; 4 - Privada | código/categoria | 2015–2024 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `TP_LOCALIZACAO` | Localização <br>_Categorias:_ 1 - Urbana; 2 - Rural | código/categoria | 2015–2024 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `TP_LOCALIZACAO_DIFERENCIADA` | Localização diferenciada da escola <br>_Categorias:_ 0 - A escola não está em área de localização diferenciada; 1 - Área de assentamento; 2 - Terra indígena; 3 - Comunidade quilombola; 8 - Área onde se localizam povos e comunidades tradicionais | código/categoria | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `TP_SITUACAO_FUNCIONAMENTO` | Situação de funcionamento <br>_Categorias:_ 1 - Em Atividade; 2 - Paralisada; 3 - Extinta (ano do Censo); 4 - Extinta em Anos Anteriores | código/categoria | 2015–2024 | 0.0 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_AGUA_POTAVEL` | Fornece água potável para o consumo humano <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_ENERGIA_REDE_PUBLICA` | Abastecimento de energia elétrica - Rede pública <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_ESGOTO_REDE_PUBLICA` | Esgoto sanitário - Rede pública <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_BANHEIRO` | Dependências físicas existentes e utilizadas na escola - Banheiro <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_BIBLIOTECA` | Dependências físicas existentes e utilizadas na escola - Biblioteca <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_LABORATORIO_INFORMATICA` | Dependências físicas existentes e utilizadas na escola - Laboratório de informática <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_QUADRA_ESPORTES` | Dependências físicas existentes e utilizadas na escola - Quadra de esportes coberta ou descoberta <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_SALAS_UTILIZADAS` | Número de salas de aula utilizadas na escola (dentro e fora do prédio) | contagem | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_INTERNET` | Acesso à Internet <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_BANDA_LARGA` | Internet Banda Larga <br>_Categorias:_ 0 - Não; 1 - Sim;    - Não aplicável para escolas sem acesso à internet | 0/1 | 2015–2024 | 12.8 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_ALIMENTACAO` | Alimentação escolar para os alunos - PNAE/FNDE <br>_Categorias:_ 0 - Não oferece; 1 - Oferece | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `IN_EDUCACAO_INDIGENA` | Escola Indígena <br>_Categorias:_ 0 - Não; 1 - Sim | 0/1 | 2015–2024 | 3.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS` | Número de Matrículas da Educação Básica | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_FUND_AI` | Número de Matrículas do Ensino Fundamental - Anos Iniciais | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_FUND_AF` | Número de Matrículas do Ensino Fundamental - Anos Finais | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_MED` | Número de Matrículas do Ensino Médio | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS_ND` | Número de Matrículas da Educação Básica - Cor/Raça Não Declarada | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS_BRANCA` | Número de Matrículas da Educação Básica - Cor/Raça Branca | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS_PRETA` | Número de Matrículas da Educação Básica - Cor/Raça Preta | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS_PARDA` | Número de Matrículas da Educação Básica - Cor/Raça Parda | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS_AMARELA` | Número de Matrículas da Educação Básica - Cor/Raça Amarela | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_MAT_BAS_INDIGENA` | Número de Matrículas da Educação Básica - Cor/Raça Indígena | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_DOC_BAS` | Número de Docentes da Educação Básica | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_TUR_BAS` | Número de Turmas de Educação Básica | contagem | 2015–2024 | 3.6 | INEP, Censo Escolar (microdados, tabela de escolas) |
| `QT_TRANSP_PUBLICO` | Número de Matrículas da Educação Básica de alunos que utilizam transporte escolar público | contagem | 2023, 2024 | 83.5 | INEP, Censo Escolar (microdados, tabela de escolas) |
