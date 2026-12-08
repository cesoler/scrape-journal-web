# Registro de uso de IA

## Modelo da aplicação

Fornecedor: Google. Acesso: Gemini API pelo servidor; o visitante não fornece chave. Modelo padrão: `gemini-3.5-flash-lite`, substituível por variável de ambiente. Temperatura 0,2, saída máxima 1.200 tokens, timeout 30 s, uma tentativa por consulta. O uso gratuito depende da conta/cota do Google; não foram implementadas compras ou ativação de faturamento.

Entrada: pergunta e títulos/subtítulos originais das notícias recuperadas, com identificadores e metadados. Uso principal: produzir síntese restrita ao contexto e identificar fontes. Saída: JSON validado pelo servidor. Ausência de notícias acima do limiar evita a chamada ao modelo. Não há busca na internet, ferramentas externas ou execução de instruções contidas nas notícias.

## Evolução dos prompts

- V1: versão inicial com uso exclusivo das notícias e citações.
- V2: explicita limites temporais, textos curtos, tratamento de notícias como dados e síntese em até dois parágrafos.
- V3: preserva as regras da V2 e adiciona estado explícito `answered`/`insufficient`, JSON e `cited_refs`. Uma recusa pode citar documentos e continuar insuficiente.

- V4: após a primeira rodada pública, restringe afirmações de ausência aos textos recuperados, evita tratar uma busca falha como prova sobre o acervo inteiro e reforça o formato individual das citações. Listas compactas como `[N1, N2]` são normalizadas para `[N1][N2]` antes da validação, sem aceitar referências inexistentes.

A primeira execução real V3 e sua revisão estão preservadas em `evaluation/execucao-publica`; a execução V4 fica em `evaluation/execucao-publica-v4`. A busca e as perguntas permanecem iguais. A segunda rodada usa o mesmo conjunto de desenvolvimento após ajustes de prompt, não um teste independente.

O texto integral de cada versão está em `backend/gerador_rag.py`. O transporte solicita JSON também para V1/V2; para reproduzir exatamente experiências antigas anteriores à mudança de contrato, deve-se usar a revisão antiga do repositório, não apenas mudar a variável.

O servidor rejeita saída vazia, estado inválido, referência inexistente, divergência entre citações e lista de referências e resposta factual sem fontes. Essa checagem verifica estrutura e identidade, não prova que a notícia sustenta a afirmação. A defesa por instruções contra conteúdo malicioso também não oferece garantia formal.

## Assistência na construção e avaliação

Foi usado um assistente OpenAI Codex para revisão do código, integração, testes, publicação, documentação, preparação das perguntas e julgamentos iniciais de relevância. O identificador exato do modelo do assistente não foi informado pela sessão e não é presumido neste registro.

Instruções principais recebidas: finalizar a aplicação oficial `scrape-journal-web`, publicar gratuitamente na Vercel, avaliar recuperação e geração com fontes e preparar título, equipe, resumo, palavras-chave e miniatura para a modalidade B, sem apresentação.

As 20 perguntas foram elaboradas a partir da leitura dos textos do próprio acervo. Antes de qualquer ajuste motivado por pontuações, foram fixadas as perguntas e as referências esperadas. O pool unido dos dois top-5 foi lido e julgado por assistente. Não houve alteração da busca após os resultados desta execução. Esses procedimentos não constituem teste cego independente nem revisão humana; a equipe pode conferir e corrigir julgamentos mantendo o histórico.

Na avaliação qualitativa, qualquer revisão feita por assistente será identificada como tal. Custo, acurácia e latência não medidos não são preenchidos com valores supostos. Respostas usadas em testes automatizados são fixtures explicitamente identificadas e não são contabilizadas como resultados do Gemini.

Referências técnicas consultadas: [saída estruturada do Google](https://aistudio.google.com/docs/structured-output) e [funções Python na Vercel](https://vercel.com/docs/functions/runtimes/python/api-directory).
