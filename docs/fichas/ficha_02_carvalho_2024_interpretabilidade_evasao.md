# Ficha de leitura 2

**Referência.** CARVALHO, C. S.; MATTOS, J. C. B.; AGUIAR, M. S. Interpretabilidade e Justiça Algorítmica: Avançando na Transparência de Modelos Preditivos de Evasão Escolar. In: *Simpósio Brasileiro de Informática na Educação (SBIE)*, 35., 2024. DOI: 10.5753/sbie.2024.242289. Disponível em: https://sol.sbc.org.br/index.php/sbie/article/view/31348. Código: https://github.com/cassiocarvalho/interpretability-and-fairness.

Lido em 11/12/2026.

## Problema
Pergunta de pesquisa: "De que forma a interpretabilidade de um modelo de AM está ligada ao desempenho preditivo entre grupos sociodemográficos?". O contexto é a predição precoce de evasão no ensino superior.

## Dados
- **Universidade:** 17.689 estudantes de graduação da UFPel, ingressantes de 2014 a 2017.
- **Variáveis e alvo:** dados do primeiro semestre (média, créditos aprovados, reprovados e trancados, exames etc.) e perfil (idade, sexo, raça, cota, origem em escola pública). O alvo é graduado (39,7%) × evadido (60,3%).
- **Ausentes:** raça 14,3%, cota 10,1% e escola pública 2,7%. Foram **imputados pela moda**.
- **Atributos sensíveis:** sexo, raça, cota e origem em escola pública.
- **Unidade:** o estudante.

## Métodos e métricas
- **Modelos:** Random Forest, XGBoost e rede neural (MLP), com SMOTE no treino.
- **Divisão:** treino 60%, teste 20% e teste 2 (20%), aleatória, repetida com **10 sementes**.
- **Método proposto, uma evolução do trabalho anterior dos autores:**
  - explicações LIME para cada instância do teste, agrupadas com k-prototypes;
  - os centroides viram "explicações centrais" e são usados para prever o teste 2;
  - **agreement** é a fração em que modelo e explicações centrais concordam, e serve como métrica de interpretabilidade.
- **Métrica de desempenho:** AUC global e por grupo, nos conjuntos teste 2, *agreement* e *disagreement*.
- **Métrica de justiça:** **desvio padrão da AUC entre as classes do atributo sensível**.
- **Testes:** teste t de Student entre execuções.

## Resultados
- **Desempenho:** AUC média no teste 2 de 0,862 (XGB), 0,854 (RF) e 0,841 (RNA).
- **Agreement:** 72,8% no RF, 66,9% no XGB e 51,5% na RNA.
- **RF e XGB:**
  - o conjunto *agreement* tem AUC **maior** que o teste 2;
  - o *disagreement* tem AUC **menor** (RF: 0,885 × 0,670).
- **Justiça (desvio da AUC entre grupos):** no RF fica similar no *agreement* e piora no *disagreement* para todos os atributos. O XGB perde justiça em cota e escola pública já no *agreement*.
- Pior AUC entre os grupos de raça: amarelos (~0,77, grupo muito pequeno) e pardos (~0,82–0,83).
- **Conclusão dos autores:** a interpretabilidade separa regiões do espaço amostral onde o modelo é melhor e igualmente justo de regiões onde é pior e menos justo. O RF tem o melhor equilíbrio.

## Limitações (apontadas pelos autores e observadas na leitura)
- **Apontadas pelos autores:** testar outras métricas de justiça e a fidelidade das explicações (trabalho futuro).
- **Observadas na leitura:**
  - **A métrica de justiça é só o desvio da AUC.** AUC igual entre grupos não garante erros iguais no limiar de decisão: um grupo pode ter muito mais falsos negativos. Não há EOD, equalized odds nem diferença de FPR.
  - **A imputação pela moda nos atributos sensíveis** coloca os 14,3% sem raça declarada na categoria mais frequente. Isso altera a composição dos grupos que depois são avaliados.
  - **Grupos pequenos:** indígenas e amarelos aparecem com p-valor "N/A" e AUC instável, mas entram no desvio padrão com o mesmo peso dos grupos grandes.
  - **Testes t entre 10 divisões aleatórias da mesma base** não são independentes: as amostras se sobrepõem, o que tende a produzir p-valores otimistas.
  - **Divisão aleatória, não temporal:** ingressantes de 2017 podem ajudar a prever os de 2014, o que não acontece em uso real.
  - O texto não deixa claro se os atributos sensíveis entram como features. Também não há análise de **proxies**, como cota e escola pública, que são correlacionadas (ρ = 0,52).
  - LIME é instável entre execuções. As "explicações centrais" dependem do número de clusters, que varia de 3 a 4.

## Oportunidade de diferenciação deste estudo
| Aspecto | Carvalho et al. (2024) | Este estudo |
|---|---|---|
| Nível e unidade | Ensino superior, estudante, uma universidade | Educação básica (EF-AF e EM), escola-ano, estado inteiro |
| Métrica de justiça | Desvio padrão da AUC entre grupos | Erros no limiar de decisão: EOD (TPR), diferença de FPR, equalized odds e DPD, com IC bootstrap |
| Explicabilidade | LIME agrupado e *agreement* | SHAP exato (TreeExplainer) por grupo e por tipo de erro (VP, FP, FN, VN) |
| Proxies | Não analisados | Força de proxy por variável, AUC do conjunto para revelar o grupo e ablação |
| Dados ausentes | Moda nos atributos sensíveis | Ausência medida e documentada; raça estimada só para descrição, com o IBGE como referência |
| Validação | Aleatória, 10 sementes | Temporal, mais janela expansível e períodos atípicos isolados |
| Contexto | Não discutido | Mudanças normativas (progressão continuada 2023, pandemia) tratadas como risco |

**Convergência.** Os dois estudos mostram que a explicação ajuda a localizar **onde** o modelo erra mais.
- **No artigo:** as instâncias em *disagreement* concentram erro e injustiça.
- **Aqui:** o SHAP mostra que os falsos negativos urbanos têm histórico neutro e porte grande, e que os falsos positivos rurais vêm de porte pequeno e município vulnerável.

A diferença é que este estudo liga a explicação a uma **métrica de erro no limiar**, à mitigação e à matriz de riscos.
