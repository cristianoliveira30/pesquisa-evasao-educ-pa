# Ficha de leitura 1

**Referência.** OLIVEIRA, M.; CABRAL, L. S.; MELLO, R. F. Análise de Modelos de Aprendizado de Máquina para a Predição do Desempenho de Alunos com Enfoque na Detecção de Viés Algorítmico. In: *Simpósio Brasileiro de Informática na Educação (SBIE)*, 35., 2024. p. 1442–1451. DOI: 10.5753/sbie.2024.241546. Disponível em: https://sol.sbc.org.br/index.php/sbie/article/view/31332.

Lido em 11/12/2026.

## Problema
Comparar algoritmos de aprendizado de máquina para prever o desempenho de estudantes e verificar qual deles prevê bem **sem** viés contra um grupo protegido. A pergunta é de seleção de modelo: qual algoritmo é "mais justo"?

## Dados
- *Students' Academic Performance Dataset* (xAPI-Edu-Data), do Kaggle: **480 estudantes**, 17 variáveis.
- O alvo tem três níveis (baixo, médio, alto). Foi binarizado em *High-Level* × *Not-High-Level*.
- O atributo sensível é o **gênero**: feminino (grupo protegido, 36%) × masculino (64%).
- A unidade de análise é o estudante. A base não é brasileira e não tem dimensão temporal nem territorial.

## Métodos e métricas
- **Modelos:** regressão logística, Random Forest, KNN e SVM.
- **Frameworks:** DALEX (extensão *fairness*, "fairness check" com limite ε) e AIF360 (IBM).
- **Métricas de fairness:** Equal Opportunity, Predictive Parity, Predictive Equality, Accuracy Equality, Statistical Parity e Disparate Impact. No AIF360: SPD, DI e EOD.
- **Métricas de classificação:** TPR, acurácia, FPR e PPV.
- O artigo não descreve a divisão treino/teste, a validação nem a semente.

## Resultados
- No DALEX, só o **KNN** passa em todas as métricas de fairness. O RF excede o limite em uma métrica, e a LR e o SVM em várias (sobretudo Statistical Parity e FPR).
- No AIF360, o KNN fica dentro dos limites aceitáveis (SPD −0,058; DI 0,928; EO −0,054). RF, LR e SVM ficam fora em SPD e DI.
- Os autores concluem que o KNN prevê o desempenho "de forma justa", com alta acurácia.

## Limitações (apontadas pelos autores e observadas na leitura)
- **Apontadas pelos autores:** base pequena (480 casos), poucas variáveis, ausência de histórico acadêmico detalhado e de fatores socioeconômicos.
- **Observadas na leitura:**
  - **Protocolo de validação não descrito.** O RF aparece com TPR = 1,0, acurácia = 1,0 e PPV = 1,0 (Tabela 3). Isso sugere avaliação na própria amostra de treino ou sobreajuste, mas o texto não permite confirmar.
  - **Inconsistência numérica.** A conclusão diz que o KNN alcançou acurácia "superior a 0,96 conforme o DALEX", mas a Tabela 3 mostra 0,927 para o KNN. O valor 0,961 é o da LR.
  - Os valores da Tabela 3 parecem ser **razões entre grupos** (formato do *fairness check* do DALEX), mas são rotulados como TPR, ACC etc. sem essa explicação.
  - **Sem incerteza:** uma única execução, sem intervalos de confiança nem repetição com sementes diferentes. Com 480 casos, as diferenças entre modelos podem ser ruído.
  - **Um só atributo sensível (gênero)**, sem interseccionalidade e sem discussão da diferença real das taxas de base entre os grupos.
  - O resumo fala em "mitigar" o viés, mas nenhuma técnica de mitigação é aplicada.
  - "Passar no limite ε" é tratado como "ser justo". Os limites são convenções do framework e não têm justificativa no contexto educacional.

## Oportunidade de diferenciação deste estudo
| Aspecto | Oliveira et al. (2024) | Este estudo |
|---|---|---|
| Dados | 480 alunos, Kaggle, estrangeiro | ~39 mil escolas-ano, dados públicos do INEP e do IBGE, Pará, 2015–2024 |
| Validação | Não descrita | Temporal (treino 2016–18, teste 2019) mais janela expansível 2017–2024 |
| Incerteza | Ausente | IC 95% por bootstrap no EOD; tamanho de grupo sempre informado |
| Atributos sensíveis | Gênero | Localização, localização diferenciada (indígena, quilombola, assentamento), rede, contexto municipal, porte |
| Leitura das métricas | "Passou no ε = justo" | DPD comparado à diferença real de taxa base; EOD e diferença de FPR como métricas centrais |
| Explicação do viés | Não há | SHAP por grupo e por tipo de erro; proxies; ablação por família de variáveis |
| Mitigação | Mencionada, não feita | Limiares por grupo testados, com custo (mais escolas sinalizadas) e efeito por etapa |
| Robustez | Não avaliada | Pandemia e regime novo isolados; deriva (PSI) |

**Lição para este projeto:** a escolha do "algoritmo mais justo" depende muito do protocolo. A Análise 3 mostra que os três modelos têm AUC e EOD parecidos. A disparidade vem dos dados e da regra de decisão, mais do que do algoritmo.
