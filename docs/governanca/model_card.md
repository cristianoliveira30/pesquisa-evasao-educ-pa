# Model card: risco de abandono escolar, escola-ano (Pará)

*Gerado por `src/relatorios/r08_governanca.py` a partir das tabelas do projeto. Não editar à mão.*

## Finalidade
Triagem anual de escolas para **apoio** (busca ativa, acompanhamento). Proibido para sanção, ranking, bônus ou financiamento, e para inferências sobre estudantes. Ver `protocolo_governanca.md`.

## Modelo
- XGBoost (400 árvores, profundidade 4), sem atributos sensíveis como feature; semente 42.
- Desfecho: escola no quartil superior (top 25%) de abandono em t+1, por ano e etapa (EF-AF e EM).
- Features (ano t): histórico de rendimento e distorção, matrículas, docentes, turmas, infraestrutura, % de raça não declarada e contexto municipal (IBGE).
- Decisão recomendada: fração por grupo de localização, recalculada a cada ano (E5q, Fase 2).

## Dados
Censo Escolar, Taxas de Rendimento e Distorção Idade-Série (INEP), 2015–2024; IBGE (Censo 2022, PIB municipal). Treino só com anos normais (pandemia 2020–21 e regime novo 2023–24 isolados).

## Desempenho (teste 2019)

| Etapa | Escolas | Alto risco | AUC | Recall | Precisão |
|---|---|---|---|---|---|
| EF-AF | 3801 | 941 | 0,86 | 0,60 | 0,59 |
| EM | 839 | 207 | 0,86 | 0,58 | 0,58 |

## Equidade (teste 2019, decisão top 25% sem mitigação)

| Etapa | Grupo | Escolas | TPR (detecção) | FPR (alarme falso) |
|---|---|---|---|---|
| EF-AF | Rural | 2475 | 0,62 | 0,21 |
| EF-AF | Urbana | 1326 | 0,39 | 0,03 |
| EM | Rural | 120 | 0,52 | 0,24 |
| EM | Urbana | 719 | 0,61 | 0,13 |

Com a decisão recomendada (E5q), o EOD rural × urbana no EF-AF foi 0,14 (2019), 0,02 (2022), 0,02 (2023) e 0,06 (2024).

## Robustez temporal (AUC, treino só com anos normais anteriores)

| Etapa | 2019 | 2020 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|
| EF-AF | 0,86 | 0,56 | 0,82 | 0,85 | 0,82 |
| EM | 0,86 | 0,36 | 0,80 | 0,55 | 0,68 |

## Situação no último ciclo avaliado (monitor de governança)

| Etapa | Rede | Ano | Antes do uso | Auditoria posterior |
|---|---|---|---|---|
| EF-AF | Estadual | 2024 | SUSPENDER | manter |
| EF-AF | Municipal | 2024 | Usar com revisão caso a caso | aplicar mitigação |
| EM | Estadual | 2024 | SUSPENDER | re-treinar/suspender, aplicar mitigação |
| EM | Municipal | 2024 | Não avaliável (recorte pequeno) | Não avaliável (recorte pequeno) |

## Limites conhecidos
- Não detecta escolas cujo abandono sobe sem aviso (histórico neutro): falsos negativos urbanos.
- Grupos quilombola e terra indígena têm poucas escolas de alto risco: avaliação estatística instável.
- Inválido para a rede estadual a partir de 2023 (progressão continuada).
- Cor/raça, INSE e IDEB não são usados como features (cobertura ou declaração insuficiente).
- Unidade escola-ano: não descreve estudantes.
