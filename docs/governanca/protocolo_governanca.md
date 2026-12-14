# Protocolo de governança algorítmica: modelos de risco de abandono escolar (Pará)

**Versão 0.1 (rascunho, 11/12/2026).** Fase 3 da Prática B. Os valores numéricos atualizados estão no model card e nos relatórios gerados, não neste texto: assim o protocolo não envelhece quando os dados são refeitos.

Este protocolo vale para qualquer modelo que priorize escolas por risco de abandono com dados públicos do INEP e do IBGE. Cada exigência vem de uma evidência das Análises 1–5 e da Fase 2. A referência entre colchetes indica o relatório (por exemplo, [A3] é o relatório 03 e [F2] é a Fase 2, relatórios 07 e 07b).

O protocolo é operacionalizado por `src/governanca.py`, que calcula os portões a cada ciclo, e pelo model card (`docs/governanca/model_card.md`).

> **Aviso.** Este documento é uma proposta técnica derivada de uma auditoria. Ele não é parecer jurídico. As referências legais indicam o que precisa ser verificado pela assessoria jurídica do órgão que adotar o modelo.

---

## 1. Finalidade e limites de uso

| Permitido | Proibido |
|---|---|
| Priorizar **apoio**: busca ativa, acompanhamento pedagógico, visita técnica, alocação de recursos de apoio | Punir, ranquear publicamente ou rebaixar escolas |
| Triagem para **revisão humana** | Definir bônus, metas ou financiamento (ex.: vínculo com metas de aprovação) [A1, risco R9] |
| Planejamento territorial (unidade escola-ano) | Qualquer inferência sobre **estudantes individuais** [A2, R10] |

- **Justificativa.** Os erros do modelo são desiguais entre grupos [A3]. Um alarme falso custa pouco quando a ação é apoio e custa muito quando a ação é sanção.
- **Regra.** A finalidade é declarada no model card. Mudar a finalidade exige um novo ciclo completo deste protocolo.

## 2. Papéis e responsabilidades

| Papel | Quem (sugestão) | Responsável por |
|---|---|---|
| Dono do modelo | Coordenação de dados da secretaria | Decisão final de uso ou suspensão; publicação do model card |
| Equipe técnica | Analistas de dados | Treino, monitor de governança, documentação, reprodutibilidade |
| Comitê de equidade | Gestão pedagógica, representantes de escolas rurais, indígenas e quilombolas, conselho de educação | Aprovar mitigação; interpretar o portão G4; receber contestações |
| Escolas e comunidades | Direções escolares; organizações indígenas e quilombolas | Contestar sinalizações; participar das decisões que afetam seus territórios |
| Auditoria externa (anual) | Universidade ou controle externo | Revisar portões, métricas e decisões |

## 3. Ciclo de vida e portões

O modelo passa por portões a cada ciclo anual. Os limites estão em `src/governanca.py` (`PORTOES`). Alterá-los é uma decisão de governança e deve ser registrada no histórico de decisões (seção 8).

### 3.1 Antes do uso (ex ante): quando o desfecho do ano ainda não existe

| Portão | Medida | Verde | Amarelo | Vermelho | Ação se vermelho | Evidência |
|---|---|---|---|---|---|---|
| **G6 Mudança normativa** | Registro de mudanças de regra (progressão, calendário, sistema de registro) por etapa × rede | Nenhuma | — | Mudança vigente | **Suspender** o modelo nesse recorte até que haja dados do novo regime | Queda da AUC do EM estadual em 2023 [A5; model card] |
| **G2 Deriva** | PSI das variáveis de histórico em relação à referência, por etapa × rede | ≤ 0,10 | ≤ 0,25 | > 0,25 | Usar só com revisão caso a caso; auditoria posterior prioritária | Deriva forte do histórico estadual em 2023–24 [A5; relatório 08] |
| **G4 Grupos pequenos** | Grupos (localização, localização diferenciada) com < 5 escolas de alto risco | Nenhum | Algum | — | Avaliação **qualitativa** com as comunidades; nada automático nesses grupos | Quilombola e terra indígena com poucas escolas de alto risco [A3, F2] |
| **G5 Orçamento** | % de escolas sinalizadas na etapa | 25% ± 3 p.p. | ± 6 p.p. | Fora disso | Recalcular a regra de decisão | Limiares fixos perderam o orçamento [F2, relatório 07b] |

### 3.2 Depois do uso (ex post): auditoria quando o desfecho é publicado (cerca de 1 ano depois)

| Portão | Medida | Verde | Amarelo | Vermelho | Ação se vermelho | Evidência |
|---|---|---|---|---|---|---|
| **G1 Desempenho** | AUC por etapa × rede | ≥ 0,75 | ≥ 0,65 | < 0,65 | Re-treinar ou suspender no ciclo seguinte | Queda forte na pandemia e no regime novo [A5; model card] |
| **G3 Equidade** | EOD rural × urbana (com IC 95%), mais as demais dimensões publicadas | ≤ 0,10 | ≤ 0,20 | > 0,20 | Aplicar mitigação aprovada pelo comitê (seção 4) | EOD acima de 0,20 sem mitigação [A3, A5] |

**Por que dois momentos.** AUC e EOD dependem do desfecho, que só é conhecido um ano depois. Antes do uso, só é possível verificar mudanças de regra, deriva dos dados e tamanho dos grupos. Um protocolo que exige "AUC verde antes de usar" não pode ser cumprido na prática.

## 4. Mitigação de viés

Com base na Fase 2 [F2]:

1. **Padrão:** regra de decisão por **fração por grupo, recalculada a cada ciclo** (estratégia E5q).
   - Foi a mais estável no tempo, mantendo o orçamento de 25% (valores no model card e no relatório 07b).
   - Exige usar a localização na decisão. Para escolas, esse dado é público e o critério é territorial. A regra deve ser publicada.
2. **Alternativa, sem usar o grupo na decisão:** reponderação no treino (E1).
   - Teve a maior redução de disparidade em 2019, mas perde efeito com o tempo (relatórios 07 e 07b).
   - Exige re-treino anual.
3. **Não usar:**
   - cota igual por grupo (E6), que inverteu a disparidade;
   - remoção de atributos sensíveis como "solução", porque o modelo os reconstrói [A4];
   - limiares de escore fixos, que perdem o orçamento.
4. **Interseccionalidade:** auditar o cruzamento localização × localização diferenciada sempre. Mitigar o cruzamento só quando todos os grupos tiverem pelo menos 5 escolas de alto risco por ano. Abaixo disso, aplicar o portão G4.
5. **Limite:** nenhuma mitigação recupera o abandono que sobe sem aviso (falsos negativos urbanos) [A4]. É recomendado um sinal complementar, como a queda de frequência no ano corrente.

## 5. Transparência e documentação

- **Model card** publicado e atualizado a cada ciclo (`docs/governanca/model_card.md`). Deve conter finalidade, dados, desempenho e equidade por grupo, limites e portões.
- **Relatório anual do monitor** (`reports/tables/08_monitor.csv` e PDF 08), público.
- **Para escolas sinalizadas:** comunicar o motivo em linguagem simples. Dizer que é triagem para apoio e explicar as principais contribuições (SHAP por família de variáveis) [A4].
- **Código e regras de decisão:** versionados, com sementes e versões de bibliotecas fixadas (`requirements.txt`).

## 6. Contestação e revisão humana

- **Revisão humana obrigatória** antes de qualquer ação. O modelo não decide sozinho.
- **Contestação:** qualquer escola pode contestar uma sinalização (ou a ausência dela) junto ao comitê de equidade, com resposta registrada.
  - **Referência legal a verificar:** a LGPD (Lei 13.709/2018) prevê revisão de decisões automatizadas para titulares de dados pessoais (art. 20). O modelo usa dados agregados de escolas, não de pessoas. Mesmo assim, adotar o mesmo padrão de revisão é boa prática.

## 7. Dados, privacidade e povos e comunidades tradicionais

- **Dados:** usar só dados públicos e agregados por escola. Não incorporar dados individuais de estudantes sem uma nova avaliação de impacto.
  - **Referências a verificar:** LGPD, art. 14 (dados de crianças e adolescentes); ECA.
- **Cor/raça:** cerca de 40% das matrículas não têm declaração. Usar só para descrição e nunca como feature. A estimativa feita com dados do IBGE é contextual e tem incerteza [A1].
- **INSE e IDEB:** não usar como feature, porque a cobertura é viesada contra escolas rurais municipais [A1].
- **Territórios indígenas e quilombolas:**
  - qualquer uso que afete esses territórios deve ser discutido com as comunidades e suas organizações;
  - as decisões nesses grupos não devem ser automatizadas (portão G4).
  - **Referência a verificar:** consulta livre, prévia e informada da Convenção 169 da OIT, internalizada no Brasil.

## 8. Calendário do ciclo anual

| Quando | O quê | Responsável |
|---|---|---|
| Publicação do Censo Escolar (ano t) | Portões ex ante (G2, G4, G5, G6); decisão de uso por etapa × rede | Equipe técnica, aprovação do dono do modelo |
| Logo após | Sinalização, revisão humana, comunicação às escolas | Gestão pedagógica |
| Publicação das taxas de rendimento (t+1) | Auditoria ex post (G1, G3); escolha da mitigação para o ciclo seguinte | Equipe técnica e comitê de equidade |
| Anual | Atualizar o registro de mudanças normativas (G6), o model card e este protocolo | Dono do modelo |
| Anual | Auditoria externa | Universidade ou controle externo |

Toda decisão (uso, suspensão, mitigação, mudança de limites) é registrada com data, responsável e evidência, no mesmo formato de `docs/decisoes.md`.

## 9. Critérios de desativação

O modelo é desativado, e não apenas suspenso num recorte, quando:
- a finalidade de apoio deixar de ser garantida (por exemplo, uso para sanção); ou
- G1 ficar vermelho em dois ciclos seguidos após re-treino; ou
- o comitê de equidade concluir que os danos aos grupos vulneráveis superam o benefício.
