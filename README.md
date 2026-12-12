# MADA. Metodologia de Análise de Divergências Anotativas

Projeto de pesquisa de mestrado dedicado a investigar se modelos de classificação supervisionada de sentimentos preservam ou ampliam divergências entre rótulos consolidados por grupos de anotadores definidos pelo gênero autodeclarado, no contexto do português brasileiro.

A MADA compara a concordância entre as fontes anotativas com a concordância entre as predições dos modelos. A medida central é **Δκ = κ_anot − κ_pred**. Valores positivos de Δκ indicam que as predições dos dois modelos concordam menos entre si do que as anotações dos dois grupos, segundo o desenho experimental adotado.

## Organização

Os notebooks, na raiz do repositório, compõem o fluxo de processamento:

| Ordem | Notebook | Função |
| --- | --- | --- |
| 1 | `fase1-tratamento-logs.ipynb` | Tratamento dos registros e consolidação dos rótulos anotativos. |
| 2 | `fase2-dados-empiricos.ipynb` | Treinamento, avaliação e análise de divergências no corpus empírico. |
| 3 | `fase3-dados-sinteticos.ipynb` | Avaliação dos classificadores em 12 cenários sintéticos. |
| 3 | `fase3-descritiva-sinteticos.ipynb` | Marginais e matrizes de contingência dos 12 conjuntos sintéticos, só leitura. |
| 4 | `fase4-resultados-gerais.ipynb` | Integração dos resultados das Fases 2 e 3, sem novos treinamentos. |
| 5 | `fase5-analise-de-erro.ipynb` | Análise de erro por frase, cruzando a concordância dos grupos com a dos modelos, sem novos treinamentos. |
| 6 | `fase6-teste-de-permutacao.ipynb` | Teste de permutação por sorteio de pessoas entre os 46 anotadores. |
| — | `complemento-metricas-dos-modelos.ipynb` | Métricas complementares a partir das predições salvas (gerado por `complemento-metricas-dos-modelos.py`), sem novos treinamentos. |
| — | `complemento-permutacao-dados-reais.ipynb` | Versão reduzida e didática do teste de permutação da Fase 6 (um classificador, um sorteio de *folds*, 99 divisões), com o critério da qualificação aplicado também a divisões sorteadas; não grava nada em `dados/`. |

O diretório `dados/` contém as entradas, os dados intermediários e os resultados versionados: `01-logs-brutos/`, `02-logs-processados/`, `03-resultados-empiricos/`, `04-resultados-sinteticos/`, `05-resultados-gerais/`, `06-complemento-metricas-dos-modelos/`, `07-analise-de-erro/`, `08-teste-de-permutacao/` e `09-descritiva-sinteticos/`. O arquivo `mqd-1465.csv` é a entrada original da Fase 1; os cenários sintéticos mantêm os nomes históricos `SynSA-XX.csv`. As saídas dos notebooks podem ser regeneradas pelo fluxo experimental, mas a regeneração **não** é requisito para consultar ou usar os resultados já versionados.

## Ambiente e instalação

Ambiente local de referência: **Python 3.13.17**, a versão registrada nas execuções do ramo `defesa`. Os arquivos `requirements.txt` e `requirements-lock.txt` documentam, respectivamente, as dependências diretas e o conjunto completo de versões do ambiente. Para reconstruir o ambiente, priorizar o lockfile.

```bash
python -m venv .venv
```

Ative o ambiente virtual pelo mecanismo correspondente ao seu sistema operacional e execute:

```bash
python -m pip install -r requirements-lock.txt
python -m pip check
```

No VS Code, selecione o interpretador da `.venv` como kernel dos notebooks. Execute as fases na ordem indicada, somente quando houver intenção explícita de regenerar os artefatos. **Preserve os arquivos versionados antes de qualquer execução que possa regravá-los.**

## Correção do alinhamento na Fase 1

O PCIbex apresentou a lista de 1.465 frases, com as duas frases repetidas dentro, e registrou no log a posição e o voto. Na versão qualificada (tag `qualificacao`, commit `d90f493`), a Fase 1 removia as repetidas e renumerava a lista antes de ler o log: a partir da posição 105, cada voto caía na frase seguinte, e a partir da posição 945, duas adiante. O número de frases, os descartes e o κ entre os grupos quase não mudam com o erro; o que o mostra é cruzar o rótulo consolidado com a classificação original do `mqd-1465.csv`. A Fase 1 passou a ler os votos pela lista de 1.465 frases, a descartar os votos das segundas ocorrências das duas frases duplicadas (posições 105 e 945), a concatenar os blocos na ordem de 1 a 10 e a verificar o alinhamento contra a classificação original do `mqd-1465.csv`. Os resultados abaixo vêm da base corrigida; os da versão qualificada ficam registrados ao final desta seção.

## Resultados de referência

Os números desta seção vêm das saídas versionadas no ramo `defesa`; o arquivo de origem de cada bloco está indicado.

**Fase 1 e Módulo I.** Corpus MQD-1222: 1.222 frases, 1.033 concordâncias e 189 divergências entre os rótulos consolidados dos dois grupos (`dados/02-logs-processados/mqd-1222-majoritarias.csv`). Concordância anotativa κ_anot = **0,766341**, IC95% bootstrap **[0,735530; 0,795738]** (`dados/03-resultados-empiricos/metricas-consistencia-baseline.csv`). Como sensibilidade da regra de consolidação, os quatro votos mais antigos de cada grupo, sem troca no empate, dão κ_anot = **0,793585** em 1.111 frases (`registro-estatistico-consolidacao.csv`).

**Desenho experimental.** Validação cruzada estratificada de 5 *folds*, repetida em 10 sorteios (sementes 42 a 51); a mesma semente vale para a partição e para os classificadores, os dois modelos do par usam os mesmos índices e o mesmo TF-IDF do *fold*, ajustado só no treino, e a estratificação é pelos rótulos masculinos. κ_pred é a média dos κ por *fold* em cada sorteio e, depois, a média dos 10 sorteios. O intervalo de Δκ vem de um bootstrap de 10.000 reamostras das frases juntas, com κ_anot recalculado nas mesmas frases e média dos 10 sorteios. A versão qualificada usava um único sorteio (semente 42), bootstrap dentro de cada *fold* e κ_anot fixo; esses procedimentos continuam calculados na semente 42, como comparação, em `comparacao-bootstrap.csv`.

**Fase 2.** Resultados empíricos (`dados/03-resultados-empiricos/divergencia-amplificacao.csv` e `significancia-delta-kappa.csv`, método "Defesa"):

| Modelo | κ_pred | Δκ | IC95% de Δκ |
| --- | ---: | ---: | ---: |
| SVM | 0,610691 | +0,155650 | [+0,119735; +0,192853] |
| Naive Bayes | 0,620626 | +0,145715 | [+0,109378; +0,183297] |
| Random Forest | 0,629015 | +0,137326 | [+0,101774; +0,173831] |
| Regressão Logística | 0,658038 | +0,108303 | [+0,071788; +0,146680] |

Médias: κ_pred **0,629592** e Δκ **+0,136749**. Os quatro intervalos ficam acima de zero, e nenhum classificador muda de faixa de Landis e Koch em relação a κ_anot. A ordem entre os classificadores varia com o sorteio: o mínimo e o máximo de Δκ nos 10 sorteios estão em `divergencia-amplificacao.csv`.

**Fase 3.** São 12 cenários `SynSA-XX` de 999 registros cada, com 333 por classe nos dois grupos. Os 48 valores de Δκ são positivos, e os 48 intervalos pelo método "Defesa" ficam acima de zero (`dados/04-resultados-sinteticos/significancia-delta-kappa-sintetico.csv`). Médias de Δκ nos 12 cenários, cada uma sobre 10 sorteios de *folds* (`delta-kappa-severidade.csv`): SVM **0,208050**, NB **0,199022**, RF **0,478017**, LR **0,188836**. As marginais e as matrizes de contingência de cada cenário estão em `dados/09-descritiva-sinteticos/`.

**Fase 4.** Integra os resultados empíricos e sintéticos em `dados/05-resultados-gerais/`, sem novos treinamentos.

**Fase 5.** Cruza, frase a frase, a concordância entre os grupos com a concordância entre os modelos, pela maioria dos 10 sorteios e pela semente 42, e abre o cruzamento pela configuração dos votos em cada grupo (`dados/07-analise-de-erro/`).

**Fase 6.** Teste de permutação por sorteio de pessoas: os 46 anotadores são redistribuídos em grupos de 26 e 20, com todos os blocos viáveis, os votos são reconsolidados e os classificadores, retreinados. São 999 divisões sorteadas, e cada uma, como a divisão real, passa pelos mesmos 10 sorteios de *folds* (sementes 42 a 51). O limiar é de 0,0125 por classificador (Bonferroni para quatro). A análise da divisão sorteada decide; a das frases comuns às duas divisões entra como sensibilidade (`dados/08-teste-de-permutacao/dez-sorteios/resumo-p-valores.csv`):

| Modelo | Δκ observado | Mediana do Δκ nulo | p, divisão sorteada | p, frases comuns |
| --- | ---: | ---: | ---: | ---: |
| SVM | +0,155650 | +0,125131 | 0,191 | 0,308 |
| Naive Bayes | +0,145715 | +0,074637 | 0,170 | 0,100 |
| Random Forest | +0,137326 | +0,113622 | 0,215 | 0,419 |
| Regressão Logística | +0,108303 | +0,077015 | 0,224 | 0,192 |

Nenhum classificador passa o limiar, e o Δκ das divisões sorteadas também é positivo. O teste mede a especificidade do recorte por gênero, e não a causa da divergência. A execução anterior, com um único sorteio de *folds* por divisão, está no histórico do repositório (commit `6f6f692`) e não é a fonte destes números.

**Complemento.** A partir das predições salvas, sem novos treinamentos, `dados/06-complemento-metricas-dos-modelos/` traz o desempenho de cada modelo contra os rótulos do próprio grupo, por gênero e por *fold* (semente 42 e os 10 sorteios), o κ entre os modelos por *fold*, o κ_pred de cada sorteio diante da fronteira de 0,60 de Landis e Koch, e as matrizes de contingência entre predições com o χ² e o V de Cramér nos 10 sorteios.

**Versão qualificada.** Com a base desalinhada e um único sorteio, a versão qualificada registrava κ_anot = 0,766397 e Δκ de 0,288793 (SVM), 0,298398 (NB), 0,264483 (RF) e 0,252425 (LR). Esses valores ficam aqui só como registro; não são resultados vigentes.

## Google Colab e limites de portabilidade

A avaliação abaixo foi feita sobre a versão qualificada, com os quatro notebooks de então, e não foi repetida para as fases e saídas acrescentadas depois.

A portabilidade foi avaliada no Colab com **Python 3.13.16** e um ambiente virtual científico isolado, instalado a partir de `requirements-lock.txt`. As dependências foram importadas nas versões fixadas e `pip check` não encontrou conflitos. Os quatro notebooks passaram na análise sintática (86 células de código); suas inicializações foram aprovadas em subprocessos com a detecção do Colab simulada. A execução direta no kernel real do Colab confirmou acesso ao repositório e ao ambiente virtual; esse kernel também conseguiu acionar o Python isolado e importar as dependências fixadas.

**Escopo da validação:** não foram executados os pipelines ou treinamentos completos no Colab, nem se certificou que a interface interativa utiliza diretamente o kernel do ambiente virtual. Portanto, a portabilidade estrutural e operacional controlada foi aprovada **com ressalvas**. A diferença entre a versão local de Python e a do Colab não autoriza alegar equivalência estrita. Permanecem quatro avisos não bloqueantes de `SyntaxWarning` relativos a sequências de escape na Fase 4.

## Integridade e versionamento

Os resultados apresentados foram reconstruídos e conferidos no ambiente local. Alterações em algoritmos, parâmetros experimentais, dados ou arquivos de resultados exigem nova avaliação específica. O repositório histórico `MIVA` é independente e deve permanecer inalterado. O projeto `mada` preserva seus dados e artefatos versionados, permitindo rastrear os resultados de referência sem exigir reexecuções desnecessárias.
