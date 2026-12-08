# Nova avaliação pública do prompt V4 com 22 perguntas

## Execução e origem dos dados

Em 07/12/2026, enviamos as 22 perguntas da Pessoa 4 à aplicação pública https://scrape-journal-web.vercel.app. A API confirmou `gemini-3.5-flash-lite`, prompt `v4`, recuperação `tfidf_hibrido` e acervo de 1.368 notícias. Houve uma tentativa por pergunta, sem repetição automática. Todas retornaram HTTP 200. As pausas entre perguntas não entram na latência registrada.

A pasta `avaliacao/execucoes/geracao-v4-22-2026-12-07/` contém as respostas brutas, resultados por pergunta, configuração da API, hashes do código local e dos dados, revisão assistida e resumo calculado. Os hashes locais não significam que todas as alterações locais estavam publicadas: o servidor tinha o fluxo V4 já publicado, enquanto o tratamento HTTP 402 adicional existia apenas localmente. Essa diferença não afetou as 22 respostas bem sucedidas.

As perguntas, o gabarito e as cinco tabelas/arquivos históricos da Pessoa 4 foram preservados. Não houve ajuste da busca ou do prompt após conhecer o resultado dessas 22 perguntas. Esse conjunto é diferente do conjunto de 20 usado durante o desenvolvimento da V4.

## Recuperação reexecutada na integração

Os resultados locais com o código atual estão em `avaliacao/execucoes/integracao-2026-12-07/`. P@5 é relevância temática nas 19 perguntas que têm gabarito de tema; Hit@5 e MRR usam as 16 respondíveis.

| Método atual | P@5 | Hit@5 | MRR |
| --- | ---: | ---: | ---: |
| TF-IDF simples de lemas sem enriquecimento | 0,263 | 0,625 (10/16) | 0,479 |
| TF-IDF híbrido | 0,389 | 0,750 (12/16) | 0,635 |

A referência simples atual não é idêntica à usada na execução histórica da Pessoa 4. O híbrido manteve os resultados históricos desse conjunto. Não se deve atribuir as diferenças da referência simples a uma mudança do híbrido nem misturar as métricas deste conjunto às do conjunto de 20 perguntas.

## Geração e revisão assistida

| Medida da execução V4 | Resultado |
| --- | --- |
| Retorno HTTP 200 | 22/22 |
| Estados do modelo | 11 `answered` e 11 `insufficient` |
| Perguntas negativas corretamente classificadas como insuficientes | 6/6 |
| Abstenções em perguntas respondíveis | 5/16: Q07, Q09, Q11, Q13 e Q15 |
| Sustentação da saída, revisão assistida | 20 sim, 2 parciais |
| Ocorrências de referências existentes | 56/56 |
| Ocorrências de citações plenamente sustentadas | 52/56 |
| Atendimento ao pedido, revisão assistida | 13 sim, 4 parciais, 5 não |
| Latência média / mediana pelo cliente | 2,340 s / 1,360 s |
| Latência média registrada pelo servidor | 1,701 s |
| Tokens informados pelo Google | 36.119 em 22 consultas |
| Custo monetário | Não informado; não estimado |

A revisão foi feita por assistente de IA após leitura de cada resposta e dos títulos/subtítulos fornecidos. Não é revisão humana independente e os julgamentos devem ser conferidos pela equipe. As 11 saídas `answered` não equivalem a 11 respostas integralmente corretas. Uma recusa pode ser fiel ao contexto recebido e, ainda assim, não atender a uma pergunta respondível no acervo completo.

**Rubrica.** Sustentação é `sim` quando os fatos são confirmáveis nos textos e metadados fornecidos; `parcial` quando há extrapolação não verificável. Contamos cada ocorrência `[N#]`, não apenas fontes distintas. O indicador de citações não mede fatos deixados sem citação: esse problema é anotado separadamente. Atendimento é `sim` para resposta adequada ou recusa correta de pergunta negativa; `parcial` para cobertura incompleta ou extrapolação; `não` quando uma pergunta respondível fica sem resposta. Cobertura parcial não implica necessariamente erro factual.

### Acertos e limitações observados

- Q01, Q02, Q03, Q05 e Q06 responderam às perguntas diretas com informações nas fontes.
- Q08 descreveu o erro do VAR usando as duas notícias pertinentes. Q16 identificou o placar 3 a 2 pela notícia de análise, sem confundir a prévia do jogo com o resultado.
- Q17 não confundiu o salário de Pulgar com sua multa rescisória. Q18 não inventou a causa da morte em investigação. Q19 não inventou o valor recebido por aposta. Q20–Q22 também reconheceram a falta da resposta.
- Q07, Q09, Q13 e Q15 não receberam a fonte esperada no ranking. As recusas restringem-se à seleção fornecida, evitando a generalização de que a informação não existe no acervo inteiro.
- Q11 teve uma abstenção conservadora adicional. O Geely EX2, ID 757, estava em quarto lugar com score 0,0763 e foi excluído pelo limiar 0,08 aplicado a cada notícia. O contexto final menciona marcas sem nomes de modelos. Isso ilustra o custo de remover resultados de baixa pontuação.
- Q04 localizou pérolas e penas especificamente no véu. O título 732 relaciona os elementos aos vestidos, mas só situa explicitamente o bordado no véu. Classificamos o detalhe como não confirmável, sem afirmar que ele seja necessariamente falso no mundo real; dois marcadores desse trecho ficaram parciais.
- Q12 descreveu como realizado um sorteio de R$ 28 milhões anunciado como futuro no ID 1018. O marcador desse trecho não sustenta a mudança temporal.
- Q20 citou a notícia 1575 para justificar o período completo do acervo. A informação de cobertura é configuração do projeto, não é comprovada por essa notícia. Os outros marcadores da resposta sustentam a menção ao primeiro turno.
- Q07 fez um resumo auxiliar sobre negociações, acordos e despedidas sem citação explícita. Q10 e Q14 têm cobertura parcial do gabarito, sem necessariamente conter fatos falsos.

Assim, quatro das 56 ocorrências de citação ficaram parciais: duas em Q04, uma em Q12 e uma em Q20. As demais 52 sustentam o trecho associado segundo esta revisão. Os critérios são conservadores e sujeitos a revisão humana; não permitem dizer que citações validadas automaticamente garantem fidelidade.

## Relação com as avaliações anteriores

A execução histórica de 22 perguntas com V2 permanece em `avaliacao/`. Ela relata revisão manual do responsável, enquanto esta rodada V4 tem revisão assistida e critérios explicitados acima. Comparações de taxa de correção ou de citações não isolam o efeito do prompt, pois mudam avaliador, critérios, ambiente e conteúdo do contexto filtrado. O comportamento de estado pode ser observado diretamente: as seis perguntas negativas que antes apareciam como `answered` passaram a `insufficient` nesta rodada. Isso não comprova melhora global da utilidade: ainda há cinco abstenções em perguntas respondíveis.

O conjunto anterior de 20 perguntas e suas rodadas V3/V4 permanece em `evaluation/`. A troca de conjunto explica por que números como 87,5% e 75% não representam uma queda medida nas mesmas perguntas. Todos os resultados foram mantidos e identificados por conjunto, versão e forma de julgamento.

## Reprodução e arquivos

```bash
python avaliacao/avaliar.py rag https://scrape-journal-web.vercel.app --output avaliacao/execucoes/NOVA_PASTA_VAZIA
```

O script grava saídas novas e não substitui uma pasta já preenchida. Seu padrão pode repetir falhas de cota; nesta rodada foi usada explicitamente uma tentativa por pergunta para registrar o resultado observado, sem repetição.

A revisão é preservada separadamente das saídas brutas em `revisao-assistida.json` e `revisao-assistida.csv`. `resumo_geracao.json` contém as métricas calculadas a partir desses registros. O documento Word atualizado incorpora o resumo e uma tabela por caso, sem substituir o documento anterior.
