# Registro de decisões metodológicas

Registre aqui cada decisão (recorte, anos, limiar de alto risco, exclusões, tratamento de 2020–2021) com data e justificativa.

| Data | Decisão | Justificativa |
|---|---|---|
| 2026-12-10 | Download direto do INEP via script; Base dos Dados descartada | Fonte oficial, reproduzível, sem conta GCP |
| 2026-12-10 | DuckDB + Parquet; sem banco SQL, AWS ou Docker | Volume final ~18 MB; reprodutibilidade no Colab |
| 2026-12-10 | Janela 2015–2024 (features t, desfecho t+1) | 9 pares de anos para validação temporal; 2020–2021 em sensibilidade |
| 2026-12-10 | Cadeia SSL do INEP completada com a intermediária RNP, sem desligar a verificação | Segurança e integridade do download |
| 2026-12-11 | ~~APROVADO~~ **SUBSTITUÍDO (ver abaixo):** desfecho principal com t+1 ≤ 2022, sem 2020–2021 (pares 15→16, 16→17, 17→18, 18→19, 21→22; teste 21→22). 2023–2024 só em robustez e estudo de caso | Aprovação ~99%, reprovação ~0,8%, abandono 0,3%: quebra de série; ver relatório 01a |
| 2026-12-11 | Rótulo único `Particular/Privada` em tabelas e gráficos | Rótulo mudou em 2016; nome deixa a mudança explícita |
| 2026-12-11 | Relatórios PDF de rascunho via matplotlib, um por análise | Sem dependências pesadas; formatação final unificada depois |
| 2026-12-11 | Harmonizar TP_LOCALIZACAO_DIFERENCIADA 2012–2018: 4→0, 5→2, 6→3 | Dicionário INEP; códigos de uso sustentável extintos em 2019 |
| 2026-12-11 | IBGE: SIDRA (Censo 2022 + PIB 2015–2023) como contexto municipal; '-' = 0 | Proxies de vulnerabilidade para todo o universo (INSE é viesado) |
| 2026-12-11 | Cor/raça do Censo NÃO é atributo sensível principal | ~40–45% não declarado |
| 2026-12-11 | PROPOSTA (a confirmar): etapa-alvo EF Anos Finais; EM secundário (rede estadual) | EM quase só estadual; grupos indígena/quilombola inviáveis no EM |
| 2026-12-11 | PROPOSTA: excluir redes privada e federal do modelo principal | Fora do foco de política pública / n pequeno |
| 2026-12-11 | PROPOSTA: porte mínimo da etapa para o rótulo, medindo quem é excluído | Escolas < 20 matrículas têm taxa muito ruidosa |
| 2026-12-11 | **REVISÃO:** 2023–24 mantidos como dados isolados; duas versões: V1 (sem 2023–24) e V2 (com 2023–24). 2020–21 fora nas duas | O modelo mira risco de abandono; o efeito do novo regime se concentra na rede estadual (~9% das escolas com EF-AF); comparar V1 × V2 mede o impacto |
| 2026-12-11 | Estimar a composição racial das matrículas: declaradas + não declaradas distribuídas pela composição do município (IBGE 2022, 5–19 anos) | 40–45% não declarado; estimativa explícita, nunca individual |
| 2026-12-11 | IBGE como contexto complementar ao INSE, de forma explícita | INSE cobre ~25% das escolas municipais rurais |
| 2026-12-11 | Escolas pequenas: estratificar (porte × localização × rede) e mostrar também o geral, sempre com n | Taxas instáveis com poucas matrículas, sem descartar escolas |
| 2026-12-11 | Pandemia (desfecho 2020–21) isolada como o regime novo: dados mantidos e marcados; versões V1_normal (principal), V2_com_regime_novo, V3_completa | Persistência do abandono cai de ~0,5 para 0,02–0,14; aprovação quase automática em 2020 (Parecer CNE 11/2020, Lei 14.040/2020) |
| 2026-12-11 | Marcar também features de pandemia (t em 2020–21); testar V1 com e sem o par 2021→2022 | Desfecho normal, mas histórico distorcido |
| 2026-12-11 | Painel escola-ano em data/processed com marcações de período | Base única para a Análise 3 |
| 2026-12-11 | TP_LOCALIZACAO_DIFERENCIADA = 8 ('povos e comunidades tradicionais', 2023+) vira grupo próprio 'Comunidade tradicional (2023+)' | Antes caía em 'Não informado'; 64–85 escolas no PA, relevante na Amazônia; só existe em 2023+ |

## 2026-12-11 — Análise 2 (desigualdades)
- Etapa EF-AF, redes estadual + municipal; ano principal 2019, robustez 2022 e V1 agrupada.
- Mann-Whitney/Kruskal-Wallis, delta de Cliff/épsilon², IC 95% bootstrap reamostrando escolas, correção de Holm.
- Vulnerabilidade: INSE só no subconjunto coberto; tercis de índice municipal IBGE (alfabetização, PIB pc, % rural) como proxy explícita do MUNICÍPIO.
- Comparação PA × demais UFs da Amazônia Legal (MA inteiro).
- Rendimento/TDI 2025 baixados mas sem uso (não há Censo 2025).

## 2026-12-11 — Decisões para a Análise 3 (usuário)
- Etapas-alvo: EM e EF-AF, ambas. Se uma não for viável (ex.: EM quase só estadual, poucos positivos), modelar só a outra e justificar no relatório.
- Não excluir redes. Se os resultados mudarem muito entre redes, reportar em grupos separados: geral, pública, privada, estadual/federal.
- Limiar de alto risco: pendente (explicado ao usuário).

## 2026-12-11 — Análise 3 (modelagem e fairness)
- Desfecho: top 25% de abandono em t+1 por ano e etapa (aprovado pelo usuário); abandono 0 nunca positivo. Sensibilidade: ≥10%.
- EF-AF e EM modelados separadamente; ambos viáveis.
- Treino 2016–18, teste 2019; robustez com modelo 2016–19 em 2022 e 2023–24.
- Modelo principal sem atributos sensíveis; variante com eles. Decisão: top 25% dos escores por ano.
- Fairness: EOD calculado só em grupos com ≥5 positivos (Particular/Privada quase sem positivos geraria TPR=0 artificial).
- Modelos salvos em models/03_*.joblib; predições em data/processed/03_predicoes.parquet (insumo da Análise 4).

## 2026-12-11 — Revisão de código (correções)
- Índice de vulnerabilidade municipal calculado uma única vez em src/ibge.py (coluna vuln_mun), lido pelas Análises 2 e 3.
- Sensibilidade ≥10%: os 3 modelos marcam a mesma fração de escolas que o rótulo (antes, limiar 0,5 tratava XGBoost diferente).
- Números do texto do relatório 03 passam a vir das tabelas. Teste em tests/test_fairness.py (grupo sem positivos fora do EOD).

## 2026-12-11 — Análise 4 (SHAP e proxies)
- XGBoost sem sensíveis, treino 2016–18, explicado em 2019; SHAP TreeExplainer; variável + indicador de ausente somados.
- Proxy = AUC da variável sozinha para separar o grupo ≥ 0,7; também AUC do conjunto (CV 5 dobras).
- Ablação por família (IBGE, infra, porte, histórico). Resultado: remover proxies não reduz o EOD; mitigação vai para a Análise 5.

## 2026-12-11 — Análise 5 (robustez, mitigação, riscos)
- Janela expansível: treino só com anos normais anteriores (2016–19, 2022), teste em cada ano 2017–2024 (XGBoost).
- Deriva por PSI vs 2016–18, todas as redes e rede estadual.
- Mitigação testada: ThresholdOptimizer (paridade de TPR por localização), limiares ajustados em 2018, avaliados em 2019/2022. Funciona no EF-AF, piora no EM; sinaliza mais escolas (não mesmo orçamento).
- Matriz de riscos com 10 riscos (prob × impacto 1–5); julgamento fundamentado nas evidências A1–A4.
- Contorno técnico: fairlearn 0.15 + pandas 3 falham com escores float32; wrapper Float64 no relatório 05.

## 2026-12-11 — Fechamento
- Matrizes de confusão por grupo incluídas no relatório 03 (seção 3b), reconstruídas das taxas por grupo.
- requirements.txt com versões fixadas (ambiente de teste, Python 3.12.3); seaborn removido (não usado).
- Fichas dos 2 artigos SBIE 2024 em docs/fichas/.
- Relatório de achados (06) lê todos os números das tabelas; peso das famílias SHAP salvo em 04_familias.csv para o 06 usar a mesma métrica do 04.

## 2026-12-11 — Fase 2: comparação de estratégias de mitigação
- 7 estratégias (E0 base; E1 reponderação; E2 atributo explícito; E3 Exponentiated Gradient/TPR; E4 ThresholdOptimizer livre; E5 limiares por grupo com orçamento 25%; E6 cota por grupo). Treino 2016–17, validação 2018, teste 2019 e 2022. Atributo protegido: localização.
- Resultado: E1 reduz o EOD rural × urbana EF-AF de 0,33 para 0,03 (2019) com custo pequeno; em 2022 só pela metade. Verificado com 5 sementes do XGBoost: EOD E1 0,00–0,08 (2019) e 0,15–0,21 (2022) contra 0,29–0,34 da base.
- E5: limiares fixados em 2018 não preservam o orçamento (23% em 2019, 17% em 2022): recalcular por ano.
- E6 inverte a disparidade (TPR urbana 0,93 × rural 0,47). E2 não muda nada. E3 reduz EOD detectando menos.
- Recomendação: E1 com monitoramento anual; alternativa E5 recalculada por ano (usa o grupo na decisão).

## 2026-12-11 — Fase 2 (testes complementares) e Fase 3
- E5q (fração por grupo recalculada por ano) mantém o orçamento e é a mais estável: EOD EF-AF 0,14 (2019, sobrecorrige urbanas), 0,02 (2022), 0,02 (2023), 0,06 (2024). E1 decai (0,03 → 0,28). Interseccional: frações cruzadas reduzem o EOD cruzado 0,35 → 0,18, instável no grupo quilombola.
- Fase 3: protocolo com portões em dois momentos. Antes do uso (G2 deriva, G4 grupos pequenos, G5 orçamento, G6 mudança normativa); depois, quando sai o desfecho (G1 AUC, G3 EOD). Motivo: AUC/EOD só existem um ano depois.
- G5 (orçamento) avaliado por etapa, não por rede (o orçamento de 25% é global).
- Limites dos portões são convenções fundamentadas, a revisar por um comitê; referências legais (LGPD art. 14 e 20, Convenção 169 OIT) marcadas "a verificar" pela assessoria jurídica.
