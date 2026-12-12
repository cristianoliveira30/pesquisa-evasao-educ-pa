# Plano de Pesquisa: Auditoria de Equidade Algorítmica (INEP / Pará)

> Resumo de trabalho do documento `Plano - Pratica B.docx`. Em caso de dúvida, vale o documento original.

**Título provisório:** Auditoria de Equidade Algorítmica em Modelos de Aprendizado de Máquina Aplicados à Educação: Uma Investigação com Dados Públicos do INEP no Contexto Amazônico.

**Prazo:** 30 dias úteis (Fase 1).

---

## 1. Escopo

| Item | Definição |
|---|---|
| Unidade de análise | **Escola-ano**. Nunca o estudante individual. |
| Recorte | **Pará** primeiro. A Amazônia Legal só entra se não comprometer o prazo e se houver comparabilidade. |
| Tarefa preditiva | Classificar escolas com **risco de taxa elevada de abandono no período seguinte** (features em *t* → desfecho em *t+1*). |
| Dados | Apenas públicos e agregados. **Não** depender de acesso via SEDAP. |

### Pergunta de pesquisa
> Modelos de aprendizado de máquina aplicados a indicadores educacionais apresentam disparidades de desempenho e equidade entre escolas de diferentes contextos socioeconômicos e territoriais da Amazônia?

---

## 2. Objetivos

### Geral
Realizar uma auditoria experimental de modelos de ML aplicados a dados educacionais, investigando qualidade dos dados, disparidades entre grupos, explicabilidade e riscos do uso desses modelos no apoio a políticas públicas.

### Específicos
1. Identificar, extrair, integrar e documentar bases do INEP e, quando pertinente, do IBGE.
2. Caracterizar qualidade, completude, representatividade e limitações dos dados.
3. Investigar desigualdades nos indicadores entre grupos de escolas.
4. Treinar e avaliar modelos com protocolo **temporalmente consistente**.
5. Calcular métricas de equidade e comparar resultados entre grupos.
6. Aplicar explicabilidade (SHAP) e investigar possíveis **proxies** de atributos sensíveis.
7. Avaliar robustez temporal e consolidar riscos e recomendações de Responsible AI.

---

## 3. Bases de dados

| Base | Informações | Uso |
|---|---|---|
| Censo Escolar (INEP) | Escolas, localização, matrículas, infraestrutura, modalidades | Variáveis explicativas |
| Indicadores Educacionais (INEP) | Rendimento, **abandono**, distorção idade-série | **Desfecho** e desigualdades |
| IDEB | Qualidade educacional | Complementar, quando compatível |
| INSE | Nível socioeconômico | Vulnerabilidade |
| Censo IBGE 2022 | Socioeconômico e territorial | Contexto regional, se a integração for válida |

**Chaves de integração:** código INEP da escola, código IBGE do município e ano.
É preciso documentar incompatibilidades, mudanças de nomenclatura, cobertura e granularidade.

**Grupos de análise:** rural × urbana; indígena e quilombola × demais; dependência administrativa (municipal, estadual, federal); faixas de INSE; outros grupos, desde que tenham amostra adequada.

**Fontes oficiais:**
- Censo Escolar: https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar
- Indicadores: https://www.gov.br/inep/pt-br/relatorio-anual-de-atividades-e-gestao-do-inep-2024/pesquisas-estatisticas-e-indicadores-educacionais/indicadores-educacionais
- Microdados: https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados

---

## 4. Análises obrigatórias

### Análise 1: Auditoria e qualidade dos dados
**Pergunta:** os dados têm problemas de representatividade, completude ou qualidade que afetem os modelos e sua interpretação?

- Inventariar arquivos, fontes, anos, unidades e dicionários.
- Quantificar registros, dados ausentes e categorias "não declarado".
- Verificar consistência entre idade, etapa, localização, dependência e indicadores.
- Identificar desbalanceamento e grupos sub-representados.
- Investigar mudanças de definições e variáveis entre anos.
- Documentar decisões de exclusão, transformação e integração.

**Entregas:** dataset tratado, dicionário de dados, tabela de caracterização, gráficos de ausentes, distribuição por localização e dependência, completude de raça/cor, relatório de qualidade.

### Análise 2: Desigualdades nos indicadores
| Dimensão | Comparação | Indicadores |
|---|---|---|
| Localização | Rural × urbana | Abandono, reprovação, aprovação, distorção |
| Território | Indígena e quilombola × demais | Indicadores comparáveis |
| Dependência | Municipal × estadual × federal | Rendimento |
| Vulnerabilidade | Faixas de INSE | Abandono, reprovação, aprovação, IDEB |
| Região | Pará × Amazônia Legal (se viável) | Indicadores comparáveis |

- Estatísticas descritivas e distribuições.
- Testes estatísticos adequados, com **tamanho de efeito e incerteza**.
- Discussão de limitações. **Sem inferência causal.**

**Entregas:** gráficos comparativos; tabelas com média, mediana e distribuição; testes; principais disparidades; limites de interpretação.

### Análise 3: Modelagem preditiva e auditoria de equidade
- **Antes de treinar**, definir e justificar o desfecho, o **limiar de alto risco**, a unidade e o horizonte.
- **Modelos:** Regressão Logística, Random Forest e XGBoost.
- **Desempenho:** Accuracy, Precision, Recall, F1 e AUC-ROC, com matriz de confusão e calibração.
- **Equidade:**

| Métrica | O que mede |
|---|---|
| Demographic Parity Difference | Diferença na taxa de classificação positiva |
| Equal Opportunity Difference | Diferença na taxa de verdadeiros positivos (TPR) |
| Equalized Odds Difference | Diferença em TPR **e** FPR |

- **Grupos prioritários:** rural × urbana; faixas de INSE; indígena e quilombola (se a amostra for suficiente).

**Perguntas a responder:**
- Qual modelo tem o melhor desempenho?
- Qual tem a maior disparidade?
- Algum grupo concentra mais erros?
- O recall de alto risco é semelhante entre os contextos?
- Existe trade-off entre desempenho e equidade?

**Entregas:** modelos, protocolo de validação, métricas gerais e por grupo, matrizes de confusão por grupo, análise de falsos positivos e falsos negativos.

### Análise 4: Explicabilidade e proxies
- SHAP global e, quando útil, exemplos locais.
- Variáveis de maior influência, comparadas entre modelos e grupos (se for metodologicamente válido).
- Associação entre variáveis territoriais e socioeconômicas e atributos sensíveis, para detectar **proxies**.

**Entregas:** gráfico de importância, SHAP global, interpretação de pelo menos 3 variáveis, discussão de proxies e limitações.

> Correlação ou importância preditiva **não prova** discriminação nem causalidade. Formular os resultados como evidências e riscos a investigar.

### Análise 5: Robustez temporal e riscos de Responsible AI
- **Validação temporal:** treinar em anos anteriores e testar no ano posterior.
- Verificar a variação de desempenho e equidade entre períodos.
- Avaliar **data drift** das variáveis e do desfecho.
- **2020 e 2021 (pandemia):** justificar exclusão, inclusão ou uso em análise de sensibilidade.

| Dimensão | Questão | Evidência |
|---|---|---|
| Equidade | Há diferenças entre grupos? | Métricas de fairness, erros por grupo |
| Transparência | As previsões são compreensíveis? | SHAP, documentação |
| Privacidade | A granularidade expõe grupos ou unidades? | Análise de reidentificação |
| Confiabilidade | O desempenho se mantém no tempo? | Validação temporal |
| Qualidade dos dados | Há problemas de completude ou representação? | Relatório de qualidade |
| Governança | Como usar e supervisionar o modelo? | Recomendações, condições de uso |

**Entrega:** matriz de riscos com evidência, prioridade justificada, limitações e recomendações. **Indício não é risco comprovado.**

---

## 5. Cuidados metodológicos (checklist)

- [ ] Unidade de análise = **escola-ano**. Não apresentar resultados agregados como evidência sobre estudantes.
- [ ] **Sem vazamento de dados:** as features precisam estar disponíveis antes ou no momento da previsão. Nada do período previsto entra no treino.
- [ ] Reamostragem e balanceamento **somente no conjunto de treino**.
- [ ] Separação **temporal** sempre que possível, com a estratégia documentada.
- [ ] Limiar de "alto risco" documentado, com **análise de sensibilidade**.
- [ ] Reportar **tamanho dos grupos e incerteza**. Nada de conclusões fortes com amostras pequenas.
- [ ] Diferença estatística **não equivale** a discriminação. Discutir contexto e limitações das métricas.
- [ ] Raça/cor: atenção à completude e à agregação. **Não inferir características individuais.**
- [ ] Reprodutibilidade: versões de bibliotecas, parâmetros, **sementes**, transformações e instruções de execução.
- [ ] Não redistribuir dados sem licença. Fornecer scripts e instruções para obtê-los.
- [ ] Respeitar a LGPD e a proteção de crianças e adolescentes, com dados agregados e minimizados.
- [ ] **Nunca fabricar resultados.** Se uma análise for inviável, documentar o motivo e propor uma alternativa.

---

## 6. Cronograma (30 dias úteis)

| Dias | Atividades | Entregas |
|---|---|---|
| 1–5 | Inventário, extração e integração; definição de unidade, desfecho e grupos | Dataset inicial, catálogo e dicionário, decisão de recorte |
| 6–10 | Qualidade e exploratória; desigualdades | Relatório de qualidade, gráficos e tabelas, primeiros achados |
| 11–17 | Modelos, validação, métricas de desempenho e equidade | Notebooks, resultados por modelo e grupo |
| 18–23 | SHAP, proxies, robustez temporal | Gráficos de explicabilidade, análise temporal |
| 24–27 | Consolidação e matriz de riscos | Matriz, síntese, limitações e recomendações |
| 28–30 | Revisão, reprodutibilidade, repositório | Colab final, GitHub, relatório consolidado |

---

## 7. Produtos finais

| Nº | Produto | Critério mínimo |
|---|---|---|
| 1 | Notebook Colab | Executável, organizado e reproduzível |
| 2 | Dataset tratado | Scripts, fontes e decisões documentadas |
| 3 | Dicionário de dados | Variáveis, definições, unidades, anos e origem |
| 4 | Relatório de qualidade | Completude, consistência, cobertura e limitações |
| 5 | Análise exploratória | Gráficos e tabelas interpretados |
| 6 | Modelos de ML | Pelo menos 3, ou justificativa técnica |
| 7 | Auditoria de equidade | Pelo menos 3 métricas por grupo |
| 8 | Explicabilidade | SHAP com interpretação |
| 9 | Robustez temporal | Avaliação ou justificativa de inviabilidade |
| 10 | Matriz de riscos RAI | Riscos, evidências e recomendações |
| 11 | Repositório GitHub | Código, README, dependências e instruções |
| 12 | Relatório de achados | **5 principais achados** com evidência |

**Evidências mínimas:** 4–6 gráficos exploratórios, 3–5 tabelas comparativas, 3 modelos, 3 métricas de equidade, 1 análise SHAP, 1 análise temporal, 1 matriz de riscos e 5 achados.
As quantidades são metas. **Qualidade e consistência metodológica valem mais.**

---

## 8. Fase 2: Leituras (SBC / SBIE 2024)

1. *Análise de Modelos de Aprendizado de Máquina para a Predição do Desempenho de Alunos com Enfoque na Detecção de Viés Algorítmico*: https://sol.sbc.org.br/index.php/sbie/article/download/31332/31135/
2. *Interpretabilidade e Justiça Algorítmica: Avançando na Transparência de Modelos Preditivos de Evasão Escolar*: https://sol.sbc.org.br/index.php/sbie/article/download/31348/31151/

**Ficha por artigo:** problema, dados, métodos e métricas, resultados, limitações e oportunidade de diferenciação deste estudo.

## 9. Desdobramentos
- **Fase 1 (este plano):** auditoria e diagnóstico de riscos.
- **Fase 2:** comparação de estratégias de mitigação de viés.
- **Fase 3:** protocolo de governança algorítmica para IA em políticas públicas na Amazônia.

> **Orientação final:** o objetivo é produzir evidência científica, não só rodar algoritmos. Toda conclusão precisa estar apoiada em tabelas, gráficos ou testes reproduzíveis.
