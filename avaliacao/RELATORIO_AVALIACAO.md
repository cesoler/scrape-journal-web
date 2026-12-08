# Avaliação do Assistente RAG (Pessoa 4)

**Responsável:** Pedro Scarelli

> **Contexto preservado da execução original:** este relatório e suas tabelas descrevem a implementação com prompt V2 avaliada pela Pessoa 4. A versão integrada usa V4, classificação explícita de insuficiência, normalização de citações e uma referência simples de recuperação corrigida. Os resultados abaixo não foram substituídos nem apresentados como nova execução. A avaliação da V4 está em [`docs/AVALIACAO.md`](../docs/AVALIACAO.md); novos testes deste conjunto ficam em `avaliacao/execucoes/`.

Este relatório avalia **separadamente** a recuperação de notícias (Pessoa 1) e a resposta gerada (Pessoa 2), como pede o plano: a busca anterior entrega notícias; o RAG acrescenta uma resposta. Não assumimos melhoria só porque o texto ficou bem escrito.

Arquivos desta pasta:

| Arquivo | Conteúdo |
| :--- | :--- |
| `perguntas.json` | 22 perguntas de teste com o gabarito (`relevantes` e `com_resposta`) |
| `avaliar.py` | Script que roda a busca (`busca`) e o RAG completo pelo back-end local (`rag`) |
| `resultados_busca.csv` | Top-5 de cada método por pergunta, com P@5, Hit@5, RR e score do 1º lugar |
| `resumo_busca.csv` | Médias por método e por tipo de pergunta |
| `resultados_rag.csv` / `respostas_rag.json` | Respostas geradas e colunas de avaliação manual (ver seção 4) |

---

## 1. Conjunto de teste e critérios

As perguntas foram escritas **antes** de rodar o sistema, a partir de uma amostra aleatória de títulos de `backend/base.csv`. O gabarito foi montado buscando cada tema no CSV por palavras-chave e lendo título e subtítulo.

| Tipo | Qtde | O que testa |
| :--- | :---: | :--- |
| Direta | 6 | Pessoa ou evento que sabemos estar na base, com as mesmas palavras do título |
| Paráfrase | 5 | Mesma informação, com palavras diferentes das usadas nas notícias |
| Múltiplas fontes | 4 | Resposta exige reunir duas ou mais notícias |
| Armadilha | 1 | O resultado óbvio ("onde assistir Botafogo x Grêmio") não tem a resposta; ela está em outra notícia (927, placar 3 a 2) |
| Tema parecido, sem resposta | 3 | A base fala do assunto, mas não traz o dado pedido (salário, causa da morte, valor do prêmio) |
| Posterior à coleta | 2 | Fatos depois de 05/10/2026 (2º turno, campeão do Brasileirão) |
| Fora do tema | 1 | Pedido sem relação com o acervo (receita de bolo) |

Esporte, entretenimento e jornalismo estão representados.

**Perguntas deixadas de fora de propósito.** As perguntas de exemplo do plano ("contratações no futebol", "medidas econômicas do governo", "seleção brasileira"), "moda" e "Copa 2030" não entram no conjunto. A busca híbrida tem um dicionário de expansão (`EXPANSAO_CONSULTA` em `recuperador.py`) escrito à mão justamente para "econômicas" e "contratações". Avaliar com essas perguntas favoreceria o método novo.

**Métricas da busca** (top-5):
- **P@5:** fração das 5 notícias que são do tema da pergunta (`relevantes`).
- **Hit@5:** pelo menos uma notícia que contém a resposta (`com_resposta`) está no top-5.
- **MRR:** 1 / posição da primeira notícia com a resposta (1,0 = em 1º lugar).
- **Score do 1º lugar:** usado para verificar o limiar de 0,08 que decide se o LLM é chamado.

**Critérios da resposta gerada** (manuais, por pergunta): resposta sustentada pelos títulos/subtítulos citados (sim/parcial/não); citações corretas (x de y); uso de conhecimento externo (sim/não); reconhecimento da falta de informação (sim/não/não se aplica); tempo de resposta.

---

## 2. Resultados da busca: `tfidf_simples` (Unidade 3) × `tfidf_hibrido` (Unidade 4)

Geral (22 perguntas; P@5 em 19 com gabarito de tema, Hit@5 e MRR nas 16 com resposta na base):

| Método | P@5 | Hit@5 | MRR | Score médio do 1º |
| :--- | :---: | :---: | :---: | :---: |
| `tfidf_simples` (referência) | 0,358 | 0,750 | 0,604 | 0,209 |
| `tfidf_hibrido` (padrão) | **0,389** | 0,750 | **0,635** | 0,216 |

Por tipo de pergunta:

| Tipo | P@5 simples → híbrido | Hit@5 simples → híbrido | MRR simples → híbrido |
| :--- | :---: | :---: | :---: |
| Direta (6) | 0,367 → 0,333 | 1,00 → 1,00 | 1,00 → 1,00 |
| Paráfrase (5) | 0,240 → 0,280 | 0,60 → 0,60 | 0,467 → 0,467 |
| Múltiplas fontes (4) | 0,500 → 0,600 | 0,50 → 0,50 | 0,250 → 0,375 |
| Armadilha (1) | 0,600 → 0,800 | 1,00 → 1,00 | 0,333 → 0,333 |
| Tema parecido, sem resposta (3) | 0,267 → 0,267 | — | — |

**Leitura:**
1. **A busca híbrida melhora pouco.** Ela traz mais notícias do tema para o top-5 (+0,03 de P@5) e sobe a notícia certa em perguntas de múltiplas fontes (Mega-Sena: de 2º para 1º lugar). Mas encontra a resposta exatamente nas mesmas perguntas que o método antigo (Hit@5 igual). Com 22 perguntas, essa diferença é pequena demais para afirmar uma melhoria.
2. **Perguntas diretas funcionam bem nos dois métodos** (Hit@5 = 1,0 e a notícia certa sempre em 1º lugar).
3. **Paráfrases são o ponto fraco**, porque a busca é lexical:
   - Q07, "Algum clube **estendeu o vínculo** de um jogador?": nenhuma das notícias de **renovação** (Pulgar, Danilo) aparece.
   - Q09, "doença **degenerativa** ... **implante no cérebro**": não encontra a notícia "Homem com **ELA** volta a falar após **chip**...".
   Os n-gramas de caracteres ajudam com variações da mesma palavra (contratação/contratar), mas não com sinônimos. Embeddings densos (ex.: BERTimbau, citado no código mas não usado) seriam o próximo passo.
4. **Perguntas amplas misturam temas.** Q13 ("preparação para as eleições de 2026") traz em 1º lugar uma notícia sobre a foto de identidade de uma atriz. O subtítulo cita "Eleições de 2026", e o texto curto dá peso alto a essa expressão, mas a notícia não trata da preparação para as eleições. Q15 (amistosos da Data Fifa) traz 4 de 5 notícias do tema, mas nenhuma com o **resultado** dos jogos.

### O limiar de 0,08 não filtra perguntas sem resposta

O LLM só deixa de ser chamado quando o melhor score é menor que 0,08. Score do 1º lugar no método híbrido:

| Grupo | Faixa de score |
| :--- | :--- |
| Perguntas com resposta na base | 0,151 a 0,412 |
| Posterior à coleta / fora do tema (Q20–Q22) | 0,125 a 0,170 |

Nenhuma pergunta ficou abaixo de 0,08: até "Me passa uma receita de bolo de cenoura" chega a 0,132 (notícia sobre um bolo que viralizou). Na prática, **toda pergunta vai para o LLM**, e quem precisa reconhecer a falta de informação é o prompt. As faixas se sobrepõem (0,170 sem resposta × 0,151 com resposta), então nenhum limiar separa bem os dois grupos com este método.

---

## 3. Como os testes foram executados

Todos os testes rodaram **localmente**, com o back-end Python do projeto (`backend/server.py`, que usa `recuperador.py` + `gerador_rag.py`) e a chave do Gemini em uma variável de ambiente da máquina. A aplicação não foi publicada, para não expor a chave da API.

```bash
pip install -r backend/requirements.txt
export GEMINI_API_KEY="..."            # ou backend/.env
python3 backend/server.py              # http://localhost:3000
python3 avaliacao/avaliar.py busca     # recuperação (não usa o LLM)
python3 avaliacao/avaliar.py rag       # RAG completo via POST /api/ask local
```

Configuração usada: `tfidf_hibrido`, top-5, `gemini-3.5-flash-lite`, prompt V2, temperatura 0,2.

---

## 4. Avaliação da resposta gerada

As 22 perguntas foram enviadas ao back-end local em 07/12/2026. Cada citação [N#] foi conferida manualmente contra o título e o subtítulo da notícia (`resultados_rag.csv`, colunas de avaliação; respostas brutas em `respostas_rag.json`).

| Critério | Resultado |
| :--- | :--- |
| Citações corretas | **78 de 78** |
| Conhecimento externo | **0 de 22** respostas |
| Resposta sustentada pelas fontes | 15 sim, 7 parcial, 0 não |
| Reconheceu a falta de informação (Q17–Q22) | **6 de 6** |
| Resposta correta para quem perguntou | 15 sim, 5 parcial, 2 não |
| Tempo de resposta (busca + LLM, local) | média 1,25 s (0,94 a 2,09 s) |
| `status` devolvido pela API | `answered` nas 22, inclusive nas 6 recusas |

### Acertos

- **Perguntas diretas (Q01–Q06): 6 de 6 corretas**, sem nenhum detalhe inventado. Exemplo, Q05: "O medicamento aprovado nos Estados Unidos para o tratamento do Parkinson é o Tavapadon [N1]..." Os dados (receptores D1/D5, +1h por dia) estão no subtítulo de 1408.
- **Juntar fontes (Q04, Q12):** o casamento de Ana Hickmann reúne 4 notícias com 9 citações, todas corretas. A Mega-Sena junta 4 concursos com os valores certos de cada um.
- **Armadilha (Q16):** o modelo respondeu "3 a 2 [N3]" com a notícia 927 e não se deixou levar pela notícia de "onde assistir", que estava em 1º lugar na busca.
- **Sem resposta (Q17–Q22): 6 de 6 recusas corretas.**
  - Q17: diz que houve "valorização salarial", mas que o valor não consta, e não confunde com a multa de R$ 50 milhões do mesmo subtítulo.
  - Q19: não inventa o valor do prêmio por aposta.
  - Q22 (receita de bolo): recusa, mesmo com o limiar de 0,08 deixando a pergunta passar.

### Erros

1. **Quando a busca falha, o modelo afirma ausência no acervo inteiro (7 respostas "parcial": Q07, Q09, Q10, Q11, Q13, Q14, Q15).** É o principal problema encontrado.
   - Q09: "As notícias do acervo... não contêm informações sobre o uso de implantes cerebrais para que pessoas com doenças degenerativas voltem a se comunicar". A notícia 1156 existe, mas não foi recuperada.
   - Q10: "Outros casais não mencionados... não constam neste acervo". As notícias 474, 402 e 353 existem.
   - O modelo é fiel às 5 notícias que recebeu, mas generaliza para "o acervo". O prompt V2 (regras 3 e 4) pede para dizer "o que NÃO consta no acervo", e o modelo segue isso mesmo sem ter visto o acervo inteiro.
   - **Correção sugerida para um prompt V3:** "diga o que não consta **nas notícias recuperadas**", e nunca afirme ausência no acervo como um todo.
2. **A interface perde citações (Q04).** O modelo escreveu `[N2, N3, N4]` e `[N1, N3]`. A regex de `extrair_fontes_citadas()` (`\[(N\d+)\]`) só reconhece um identificador por colchete, então N1 e N4 aparecem como "não citadas" nos cards, embora a resposta as cite. Correção: aceitar listas, por exemplo extraindo todos os `N\d+` de dentro de cada `[...]`, ou exigir no prompt o formato `[N1][N2]`.
3. **Estilo:** o recorte temporal (22/06–05/10/2026) é repetido em respostas que foram respondidas (Q02, Q11, Q12, Q16). A regra 4 do prompt pede para não fazer isso.

### A busca é o gargalo, não a geração

As 2 respostas "não" e as 5 "parcial" de "correta para o usuário" coincidem com as falhas de recuperação da seção 2 (Q07, Q09, Q11, Q13, Q14, Q15, além do fechamento da Q10). Quando a notícia certa está no top-5, a geração está correta. Por isso, a melhoria com maior efeito seria na busca (embeddings, para resolver paráfrases), e não no modelo.

### O campo `status` não mede recusa

As 6 recusas corretas vieram com `status: "answered"`, porque todas citam alguma notícia ao explicar o que encontraram. Na interface, o aviso de "informação insuficiente" nunca aparece nesses casos. Uma correção possível seria pedir ao modelo um marcador explícito de recusa no prompt, ou classificar a resposta antes de definir o `status`.

### Custo

As consultas usaram créditos pré-pagos de um projeto no Google AI Studio. Cada consulta envia cerca de 1 a 1,5 mil tokens (regras + 5 notícias) e recebe 100 a 300 tokens. O custo exato está no painel de uso do AI Studio; não estimamos o valor em reais porque o preço do modelo não foi registrado.

Erro de tratamento encontrado em `gerador_rag.py`: quando os créditos acabam, a API devolve `HTTP 402 RESOURCE_EXHAUSTED`, e o código mostra a mensagem de limite temporário ("aguarde alguns segundos"), que está errada.

---

## 5. Limitações da avaliação

- 22 perguntas e um único avaliador para o gabarito: os números indicam tendências, não diferenças estatisticamente significativas.
- O gabarito considera só título e subtítulo (a base não tem o corpo das matérias).
- P@5 tem teto quando a base tem poucas notícias do tema (ex.: Q05 tem 1 notícia relevante, então o máximo é 0,2). Por isso o Hit@5 e o MRR são apresentados ao lado.
- Custo: o plano gratuito tem custo zero, mas limites de requisições. Com créditos pré-pagos, o custo depende do saldo do projeto.
