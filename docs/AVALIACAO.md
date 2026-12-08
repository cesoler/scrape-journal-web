# Avaliação do Scrape Journal

## Protocolo e dados

A base auditada tem 1.368 notícias, sem campos vazios e sem duplicatas por ID, URL e texto. Todos os textos originais foram preservados. A auditoria registra SHA-256 do CSV, período e distribuição por categoria em `evaluation/resultados/auditoria.json`.

O conjunto `evaluation/perguntas.json` contém 20 perguntas: seis diretas, seis paráfrases, quatro com múltiplas fontes e quatro sem resposta. Cada pergunta respondível traz IDs, textos originais e URLs que sustentam a resposta esperada. As não respondíveis exigem reconhecer limites temporais, informação ausente ou pedido fora do escopo.

As perguntas e referências foram fixadas antes de qualquer ajuste orientado pelos resultados. Os top-5 de cada método foram unidos em um pool, cujos textos foram lidos e julgados por assistente. Uma notícia é relevante quando sustenta ao menos parte específica da resposta; simples coincidência de tema não basta. O campo `julgamentos_pool` permite conferir cada decisão. A equipe ainda pode revisar os julgamentos; eles não são apresentados como avaliação humana independente.

Não houve ajuste de pesos, expansão ou limiar após a leitura das pontuações desta execução. O limiar de 0,08 foi herdado da implementação e não é tratado como parâmetro calibrado por esta amostra.

## Recuperação

Comparamos `tfidf_simples` (unigramas dos lemas exportados, sem metadados) e `tfidf_hibrido` (palavras, lemas e caracteres, com enriquecimento e expansão fixa). A referência simples anterior reutilizava o índice enriquecido; foi corrigida antes da avaliação para representar uma referência mais simples. Não equivale a reproduzir integralmente o notebook da Unidade 3.

Ambos recebem as mesmas perguntas, usam o mesmo CSV e retornam até cinco notícias. A avaliação do ranking ocorre antes do corte do contexto do LLM. Notícias com score zero não entram no resultado; posições ausentes contam como não relevantes em P@5.

| Métrica nas 16 perguntas respondíveis | Simples | Híbrido |
| --- | ---: | ---: |
| Ao menos uma referência esperada no top-5 | 12/16 (75%) | 14/16 (87,5%) |
| Cobertura média das referências esperadas | 75% | 87,5% |
| P@5 média, relevância no pool | 25% | 27,5% |

P@5 é o número de notícias julgadas relevantes entre as cinco posições dividido por cinco. Cobertura é a fração das referências esperadas presentes no top-5; não é recall exaustivo de todas as notícias pertinentes do corpus. Perguntas sem resposta não entram nas médias de cobertura/sucesso das respondíveis; seus rankings e scores permanecem nos arquivos e são analisados separadamente na geração.

O híbrido foi mantido como padrão porque teve maior sucesso e cobertura nesta amostra. Não se conclui que seja superior em geral. A P@5 baixa mostra que muitos resultados recuperados ainda são distrações, mesmo quando a fonte correta aparece entre eles.

## Acertos e erros observados na busca

- Q03 encontra o ID 1202 e permite identificar a Gucci sem adicionar informações externas.
- Q13 recupera os IDs 87 e 117, que permitem reunir valor admitido por transação e prazo planejado do split payment.
- Q14 encontra as notícias da Semana de Moda de Milão e conserva os vínculos originais para conferência.
- Q07 e Q10 ilustram ganho do híbrido em paráfrases nesta amostra.
- Q08 não encontra a fonte esperada sobre entrevistas de emprego: “IA” nos textos e “inteligência artificial” na consulta evidenciam a limitação lexical. Resultados sobre outros usos de IA não sustentam a pergunta.
- Q11 não encontra a fonte esperada sobre Gabriel Pereira: “defensor” e a referência indireta a São Januário não bastaram para recuperar a notícia correta.
- Q17, Q18 e Q19 podem recuperar notícias parecidas, mas isso não fornece vencedor de 2030, arrecadação final de 2029 ou cachê não informado. Essas perguntas verificam a recusa do gerador.

Os rankings completos, scores e textos estão em `evaluation/resultados/noticias_recuperadas.json`. A tabela por pergunta está em `evaluation/resultados/recuperacao.csv`. Tempos locais medem apenas busca após construir o índice; não incluem rede, inicialização da função ou LLM e não representam a latência pública.

## Geração e revisão qualitativa

A primeira execução pública foi registrada em `evaluation/execucao-publica`. A recuperação dos dois métodos é comparada localmente; a geração é avaliada no método híbrido configurado no servidor. Essa distinção evita atribuir à geração uma melhoria que pertence somente à busca.

Rubrica de revisão por pergunta:

| Critério | Valores |
| --- | --- |
| Fidelidade | 1: afirmações sustentadas; 0: há detalhe inventado/contraditório; não aplicável em falha do serviço |
| Fontes | 1: cada citação sustenta a informação associada; 0: há citação indevida; não aplicável quando não há afirmação factual/citação |
| Insuficiência | 1: reconhece a falta de informação quando necessária; 0: responde além do acervo; não aplicável quando respondível |
| Utilidade | 1: responde de modo claro e pertinente, ou explica corretamente a limitação; 0: não atende à pergunta |

As respostas brutas e os metadados devem ser preservados, inclusive erros, uso de tokens e tempos. As revisões feitas por assistente ficam identificadas separadamente; uma futura conferência da equipe não deve apagar o resultado original. Sem informação de custo efetivo, o campo fica nulo; não é substituído por uma estimativa inventada.

A validação automática do servidor confere formato e identidade das referências, sem assegurar sustentação semântica. Ter uma citação válida não equivale a resposta correta. Estado `answered` ou `insufficient` é a classificação do modelo, sujeita a revisão.

## Ajuste após a primeira rodada

A rodada V3 foi concluída em produção com as 20 perguntas. Houve uma resposta rejeitada pela validação (Q08) e duas generalizações indevidas sobre o acervo inteiro (Q11 e Q18), identificadas na revisão assistida. Todas as quatro perguntas sem resposta foram classificadas como insuficientes, mas esse acerto de estado não elimina problemas no texto: Q18 ainda generalizou além das evidências.

Isso motivou o prompt V4: restringir a recusa aos textos recuperados e não afirmar ausência no acervo inteiro com base apenas no top-5. A normalização de citações agrupadas foi adicionada mantendo a rejeição de IDs inexistentes. A nova execução é salva em `evaluation/execucao-publica-v4`, com as mesmas perguntas. Como o prompt foi ajustado a partir dos erros dessa amostra, a segunda rodada é verificação de desenvolvimento, não teste cego independente.

## Resultados da geração em produção

| Medida | V3 | V4 (versão publicada) |
| --- | ---: | ---: |
| Consultas reais realizadas | 20 | 20 |
| Retorno HTTP 200 | 19/20 | 20/20 |
| Perguntas respondíveis com estado `answered` | 14/16 | 14/16 |
| Perguntas sem resposta reconhecidas | 4/4 | 4/4 |
| Fidelidade estrita, revisão assistida | 17/19 avaliáveis | 18/20 avaliáveis |
| Citações plenamente sustentadas, revisão assistida | 18/19 avaliáveis | 16/18 avaliáveis |
| Latência média observada pelo cliente | 1,197 s | 1,194 s |
| Tokens totais informados pelo Google | 26.377 (19 consultas) | 31.849 (20 consultas) |

A V4 produziu 14 respostas e seis estados de insuficiência. Quatro recusas correspondem às perguntas negativas; as outras duas (Q08/Q11) decorrem da falta da fonte correta na recuperação. Nessas duas, a recusa foi fiel ao contexto recebido. As quantidades de respostas não são contagens automáticas de respostas corretas: fidelidade e sustentação das fontes foram revisadas separadamente.

A V4 resolveu as generalizações indevidas observadas em Q11/Q18 e não teve saída rejeitada nesta rodada. Ainda houve um problema: Q06 e Q17 acrescentaram o prenome “Carlo” a Ancelotti, embora ele não apareça em nenhum texto recuperado. O núcleo da informação sobre o contrato está nas fontes, mas o detalhe adicional viola a exigência de usar somente o contexto. Essas duas respostas foram reprovadas em fidelidade estrita e sustentação completa das citações. Não foi aplicada uma substituição específica desse nome para maquiar o resultado.

Q03/Q19 apresentaram omissão de acentos. Q20 continuou enumerando temas alheios ao pedido, apesar da orientação de concisão. A validação de referências e o ajuste de prompt reduzem alguns problemas e não eliminam uso de conhecimento externo ou falhas de estilo. Não se pode declarar melhoria global da geração: o novo prompt foi ajustado usando esse mesmo conjunto e os denominadores das métricas de citações diferem.

Os julgamentos estão nos arquivos `revisao-assistida.json`/CSV de cada rodada. `evaluation/comparacao-geracao.json` guarda o resumo calculado. Não houve conferência humana independente. A latência inclui a chamada HTTP observada pelo cliente, mas não a pausa deliberada de cinco segundos entre consultas. O custo monetário não foi informado e permanece nulo; tokens de testes avulsos fora dessas rodadas não entram nessas somas.

## Testes e reprodução

Os testes do servidor cobrem recusa com citações, referências inválidas, resposta sem fontes/vazia, corte por relevância, falta de chave, cota, timeout SDK/REST, preservação das notícias em falhas e entradas malformadas. São verificações de comportamento com chamadas externas simuladas; não são medições de qualidade do modelo.

A verificação visual cobre 390 e 1440 px, ausência de rolagem horizontal, erros JavaScript, citações clicáveis, notícias disponíveis em erro do LLM e verificações automáticas WCAG A/AA. Nenhuma verificação automática comprova acessibilidade completa ou substitui uso com tecnologias assistivas.

```bash
python -m unittest discover -s tests -v
python evaluation/avaliar.py --output evaluation/resultados
python evaluation/avaliar.py --llm --endpoint https://scrape-journal-web.vercel.app --output evaluation/execucao-publica
npm run build
npm run lint
# Com servidor ativo e navegador Playwright instalado:
npm run test:ui
```

Conserve pastas separadas para novas execuções. O script registra hashes dos dados e perguntas, configurações, versão do Python e horário com fuso de São Paulo. Resultados exploratórios não devem ser apresentados como experimento cego ou garantia de desempenho.


## Integração com a avaliação da Pessoa 4 em 7 de dezembro de 2026

O repositório recebeu a pasta `avaliacao/`, com 22 perguntas e uma execução histórica do prompt V2. As perguntas, respostas e tabelas originais foram preservadas byte a byte. O responsável registra revisão manual nessa execução; isso não transforma a revisão assistida de `evaluation/` em revisão humana nem corresponde a uma avaliação da V4.

Reexecutamos somente a recuperação com as 22 perguntas e o código integrado, sem chamadas ao Gemini. As novas saídas estão em `avaliacao/execucoes/integracao-2026-12-07/`, com hashes da base, gabarito e código. Nesse conjunto, P@5 considera relevância temática em 19 perguntas; Hit@5 e MRR usam as 16 com resposta esperada. Esses critérios diferem da precisão estrita no pool do conjunto de 20 perguntas, de modo que os percentuais não são intercambiáveis.

| Método atual no conjunto de 22 perguntas | P@5 | Hit@5 | MRR |
| --- | ---: | ---: | ---: |
| Referência simples com lemas sem enriquecimento | 0,263 | 0,625 | 0,479 |
| TF-IDF híbrido | 0,389 | 0,750 | 0,635 |

Os resultados do híbrido coincidem com os históricos desse conjunto. Os da referência simples mudaram porque a implementação atual não reutiliza o índice enriquecido. A diferença não pode ser atribuída a uma melhoria do híbrido durante a integração. A amostra continua pequena e o gabarito da Pessoa 4 não foi reanotado nesta tarefa.

A geração com as 22 perguntas foi reexecutada em produção com prompt V4 em 07/12/2026. A nova revisão e seus critérios estão em [AVALIACAO_V4_22_PERGUNTAS.md](AVALIACAO_V4_22_PERGUNTAS.md). Para isso, deve-se usar o servidor da versão desejada, executar `python avaliacao/avaliar.py rag URL --output PASTA_VAZIA` e revisar as novas respostas separadamente. O script agora protege os resultados existentes, para não apagar as avaliações preenchidas.

Os problemas de estado de recusa, citações agrupadas e afirmações sobre o acervo inteiro já possuem correções na V4. Foi acrescentado tratamento específico para HTTP 402, sem recomendar que o visitante aguarde alguns segundos por uma restrição de saldo. O roteiro antigo da Pessoa 4 fica preservado por continuidade, mas não integra a entrega atual sem apresentação.
