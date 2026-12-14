# Auditoria de Equidade Algorítmica: INEP / Pará

Auditoria de fairness em modelos de ML que preveem risco de abandono escolar no nível escola-ano, com dados públicos do INEP.
O plano completo está em [PLANO.md](PLANO.md).

## Estrutura
```
data/raw/         dados brutos baixados do INEP/IBGE (não versionados)
data/interim/     dados intermediários (filtrados PA, padronizados)
data/processed/   painel escola-ano final para modelagem
notebooks/        pratica_b_colab.ipynb (pipeline completo); 00..05 esqueletos
src/              código reutilizável (config, download, preparação, métricas)
reports/figures/  gráficos gerados
reports/tables/   tabelas geradas
docs/             dicionário de dados, decisões, fichas de leitura
```

## Notebook (Colab)
`notebooks/pratica_b_colab.ipynb` roda o projeto inteiro: instala dependências, baixa e prepara os dados (pula o que já
existe), executa as 5 análises e mostra figuras e tabelas principais, terminando com a síntese. O código das análises fica
em `src/`; o notebook só chama os scripts. No Colab, ajuste `REPO_URL` na primeira célula (ou envie o projeto em .zip).
Testado localmente de ponta a ponta (11/12/2026), sem erros.

Os notebooks `00`–`05` são esqueletos da estrutura inicial e ainda estão vazios.

## Como executar
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.download     # baixa ~1,2 GB de ZIPs do INEP para data/raw/ (2015–2024)
python -m src.preparar     # filtra o Pará e gera Parquet em data/interim/ (~10 min)
python -m src.ibge         # indicadores municipais do IBGE (API SIDRA)
python -m src.painel       # painel escola-ano (features t, desfecho t+1, marcações de período)
jupyter lab
```
Semente aleatória: `src/config.py` (`SEED = 42`). Fontes e datas de acesso: [docs/catalogo_dados.md](docs/catalogo_dados.md).

## Dados gerados (`data/interim/`, ~18 MB)
| Arquivo | Conteúdo | Linhas (PA, 2015–2024) |
|---|---|---|
| `censo_escolas_pa.parquet` | Censo Escolar, tabela de escolas, 474 colunas (texto) | 127.844 escola-ano |
| `rendimento_pa.parquet` | `TX_{APROV,REPROV,ABAND}_{etapa}` (FUN, FUN_AI, FUN_AF, FUN_01..09, MED, MED_01..04, MED_NS) | 97.467 |
| `distorcao_pa.parquet` | `TDI_{etapa}` | 98.305 |
| `inse_pa.parquet` | INSE por escola (SAEB 2019, 2021, 2023) | 11.479 escola-edição |
| `ibge_municipios_pa.parquet` | População, densidade, % rural, % indígena, % quilombola, alfabetização (Censo 2022), PIB 2015–2023 | 144 municípios |

Chave: `(NU_ANO_CENSO, CO_ENTIDADE)`. 100% das escolas dos indicadores casam com o Censo.

## Painel e versões do experimento
`data/processed/painel_escola_ano.parquet` (`src/painel.py`) tem uma linha por escola em atividade × ano *t*, com o histórico de *t* e o desfecho (abandono EF-AF e EM) em *t+1*.

| Versão | Anos de desfecho | Uso |
|---|---|---|
| **V1_normal** | 2016–2019, 2022 | **principal** |
| V2_com_regime_novo | V1 + 2023–24 | sensibilidade (marcação `flag_regime_novo`) |
| V3_completa | V2 + 2020–21 | sensibilidade (marcação `flag_pandemia_*`) |

Marcações: `periodo_desfecho` (normal / pandemia / regime_novo), `flag_pandemia_desfecho`, `flag_pandemia_features` (o par 2021→2022 tem features de pandemia) e `flag_regime_novo` (rede estadual com desfecho ≥ 2023). Motivos e dados: [reports/pdf/01b_periodos_atipicos.pdf](reports/pdf/01b_periodos_atipicos.pdf). A evidência principal é a persistência do abandono entre anos (Spearman): cerca de 0,5 em anos normais, 0,02–0,14 na pandemia e 0,02 na rede estadual em 2023→24, enquanto a municipal se mantém em 0,42–0,46.

## Decisões técnicas

### Aquisição dos dados
- **Download direto dos arquivos oficiais do INEP** (`download.inep.gov.br`), por script (`src/download.py`).
  Motivo: fonte oficial citável e reproduzível sem cadastro. A *Base dos Dados* (BigQuery) foi descartada para não depender de conta GCP nem de fonte intermediária.
- **Nomes de arquivo variam entre anos.** O script tenta uma lista de padrões de URL por base (ex.: `TAXA_REND_2016_ESCOLAS.zip` × `tx_rend_escolas_2019.zip`). Os links foram obtidos das páginas oficiais do INEP.
- **Certificado SSL:** o servidor do INEP envia a cadeia incompleta. **Não** desligamos a verificação: `certs/ca_bundle_inep.pem` = CAs do sistema + intermediária *RNP ICPEdu GR46 OV TLS CA 2025* (GlobalSign), baixada do endereço AIA do próprio certificado. Ao expirar/trocar, repetir esse procedimento.
- **Janela 2015–2024**: features no ano *t*, desfecho (abandono) em *t+1*, gerando 9 pares de anos.

### Armazenamento: DuckDB + Parquet (sem banco SQL, sem nuvem)
- **Volume real é pequeno:** ~1,2 GB de ZIPs → **~18 MB** em Parquet após filtrar o Pará. Cabe em qualquer máquina e no Colab gratuito.
- **SQL não reduz tamanho**; o que reduz é filtrar (PA + tabela de escolas) e usar formato colunar. Um Postgres ocuparia mais que o Parquet.
- **DuckDB** permite consultas SQL direto sobre CSV/Parquet, sem servidor (`pip install duckdb`), e lê o CSV de ~220 MB/ano do Censo sem estourar a memória.
- **AWS / banco em nuvem descartados:** quebrariam a reprodutibilidade (credenciais, custo) e o entregável é Colab + GitHub.
- **Docker:** opcional, só no fim, como extra de reprodutibilidade. `requirements.txt` + scripts já bastam.
- Os ZIPs em `data/raw/` podem ser apagados após o preparo; `src/download.py` os recria.

### Preparação (`src/preparar.py`)
- **Censo:** extrai só o CSV de escolas (encoding latin-1, `;`), filtra `CO_UF = 15` e mantém **todas** as colunas como texto. A seleção e tipagem ficam para a Análise 1. Anos com colunas diferentes são unidos por nome (`union_by_name`); colunas ausentes em um ano viram NULL.
- **Indicadores (xlsx):** cabeçalho de várias linhas e códigos de coluna que mudam por ano (`tap_FUN` em 2015 × `1_CAT_FUN` em 2023). A linha de cabeçalho é localizada pela célula `CO_ENTIDADE` e as colunas são renomeadas **por posição** para nomes padronizados. A ordem das etapas é igual em todos os anos, e o script valida a contagem de colunas (`assert`) para falhar se o layout mudar.
- Na distorção de 2015 existe uma coluna extra `CO_UF`, que é descartada.
- `--` e `***` (sem informação / sigilo) viram NULL.
- **Validações feitas:** chave escola-ano sem duplicatas; taxas entre 0 e 100; aprovação + reprovação + abandono = 100.

### Achados iniciais a investigar (Análise 1)
- **Abandono médio cai muito em 2020** (pandemia: EF-AF 2,8%, EM 1,0%), como esperado.
- **2023–2024: queda investigada** → [reports/pdf/01a_investigacao_abandono_2023_2024.pdf](reports/pdf/01a_investigacao_abandono_2023_2024.pdf).
  Concentrada na **rede estadual** do Pará: EM 11,6% → 0,3%, com aprovação ~99% e reprovação ~0,8% (mesma assinatura de 2020). A rede municipal segue normal. O Pará é o caso mais extremo do país (−97%), mas PR, MT e PI também caem forte. Causa não identificável só com dados do INEP (hipótese: mudança de política ou de registro).
  **Decisão (revisada):** manter 2023–24 como dados isolados e rodar **duas versões**: **V1** (desfechos 2016–19 e 2022) e **V2** (V1 + 2023–24, com indicador de "regime novo"). 2020–21 ficam fora nas duas. O alvo é risco de abandono, e no EF a rede estadual é só ~10% das escolas, então o impacto é localizado. Ver `ANOS_DESFECHO` em `src/config.py` e [docs/decisoes.md](docs/decisoes.md).
- Rótulo da rede privada muda de `Particular` (2015) para `Privada` (2016+). Em tabelas e gráficos aparece como **`Particular/Privada`**.
- **Causa confirmada em fonte externa e nos dados:** em 2023 a SEDUC-PA adotou progressão continuada (no EM só reprova no 3º ano). Nos dados, reprovação e abandono no 1º e 2º anos do EM estadual são exatamente 0,0% em 2023.

### Análise 1: decisões e achados ([reports/pdf/01_qualidade_dados.pdf](reports/pdf/01_qualidade_dados.pdf))
- **IBGE via API SIDRA** (`src/ibge.py`, com cache em `data/raw/ibge/`): no SIDRA, "-" significa zero absoluto (quilombola) e foi tratado como 0. O % indígena é calculado sobre a população residente. Atenção: os dados do Censo 2022 são fixos no tempo, então testar a sensibilidade sem eles.
- **INSE**: disponível só em 2019/2021/2023 e **viesado**: cobre ~92–98% das escolas urbanas e só ~25% das municipais rurais.
- **Cor/raça**: cerca de 40–45% das matrículas não declaradas. A **composição é estimada** como declaradas + não declaradas distribuídas pela composição racial do município (IBGE 2022, 5–19 anos, tabela 9606). Isso é explícito, agregado e nunca individual. O método dilui grupos concentrados (escolas indígenas e quilombolas), então reportamos sempre as duas leituras.
- **INSE × IBGE**: os indicadores do IBGE iluminam o contexto onde o INSE não chega (INSE municipal × PIB per capita: ρ=0,74; × % rural: ρ=−0,56). Rotulados como "contexto municipal (IBGE)", sem substituir o INSE.
- **Localização diferenciada**: códigos de 2012–2018 harmonizados (4→0, 5→2, 6→3), conforme o dicionário do INEP.
- **EM é quase todo estadual** (só 7 escola-ano municipais) e tem poucas escolas indígenas e quilombolas. Por isso a **etapa-alvo recomendada é EF Anos Finais**.
- **Escolas pequenas**: não são descartadas. Os resultados aparecem no geral e por estrato (porte × localização × rede), sempre com n (`reports/tables/01_porte_estratos.csv`).
- **2023–24 no Fundamental**: há seção própria no relatório 01, por rede, localização e série. Na rede estadual, o 6º e o 8º anos zeram em 2023 (meio de ciclo); a rede municipal segue a tendência.
- Contexto político (pandemia, Novo EM, progressão continuada no PA, Lei estadual 10.181/2023, Pé-de-Meia) está documentado com fontes no relatório.

## Relatórios PDF (rascunhos)
Cada análise gera um PDF de trabalho em `reports/pdf/` e figuras em `reports/figures/`, via scripts em `src/relatorios/`:
```bash
python -m src.relatorios.r01a_abandono_2023_2024   # 01a: queda do abandono 2023–24
python -m src.relatorios.r01_qualidade_dados        # 01: Análise 1, qualidade dos dados
python -m src.relatorios.r01b_periodos_atipicos     # 01b: pandemia e regime novo isolados
python -m src.preparar amazonia                      # rendimento das UFs da Amazônia Legal
python -m src.preparar ufs                           # abandono do EM estadual por UF, 2021–2024 (relatório 01a)
python -m src.relatorios.r02_desigualdades           # 02: desigualdades (Análise 2)
python -m src.modelagem                              # treina modelos da Análise 3
python -m src.relatorios.r03_modelagem_fairness      # 03: modelagem e fairness
python -m src.relatorios.r04_shap_proxies           # 04: SHAP e proxies
python -m src.relatorios.r05_robustez_riscos         # 05: robustez, mitigação e matriz de riscos
python -m src.relatorios.r06_achados                 # 06: relatório final, 5 achados
python -m src.relatorios.r07_fase2_mitigacao         # 07: Fase 2, comparação de mitigações
python -m src.relatorios.r07b_fase2_testes           # 07b: limiares recalculados e interseccional
python -m src.governanca                             # Fase 3: monitor de portões
python -m src.relatorios.r08_governanca              # 08: governança + model card
python -m pytest tests -q                            # testes
```
Tabelas em CSV vão para `reports/tables/`.
- Gerados só com matplotlib (`src/relatorios/pdf.py`), sem LaTeX nem pandoc, para rodar também no Colab.
- **São rascunhos.** A formatação final será unificada depois, no formato exigido.
- **Convenção de quantidades:** contagens aparecem como `1.234 (12,3%)` quando há um total natural (`src/relatorios/formato.py`). O denominador de cada % é indicado na legenda da tabela ou do gráfico.

## Fichas de leitura
- `docs/fichas/ficha_01_oliveira_2024_vies_desempenho.md`: Oliveira, Cabral e Mello (SBIE 2024).
- `docs/fichas/ficha_02_carvalho_2024_interpretabilidade_evasao.md`: Carvalho, Mattos e Aguiar (SBIE 2024).

## Governança (Fase 3)
- `docs/governanca/protocolo_governanca.md`: protocolo (finalidade, papéis, portões, mitigação, transparência, contestação, comunidades, desativação).
- `docs/governanca/model_card.md`: gerado pelo relatório 08 a partir das tabelas.
- `src/governanca.py`: monitor que aplica os portões por etapa × rede e ano; limites em `PORTOES`, mudanças normativas em `MUDANCAS`.
