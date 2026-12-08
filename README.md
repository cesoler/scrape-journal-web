# Scrape Journal — assistente de notícias com fontes

Aplicação da modalidade B da Mostra Virtual de PLN. A pessoa pergunta sobre um acervo histórico, o sistema recupera notícias e o Google Gemini produz uma síntese com referências clicáveis. O visitante **não precisa informar chave de API**: a configuração fica exclusivamente no servidor.

- Aplicação: https://scrape-journal-web.vercel.app
- Repositório oficial: https://github.com/cesoler/scrape-journal-web
- Coleta e etapas anteriores: https://github.com/cesoler/scrape-journal
- Material de inscrição: [entrega/inscricao.txt](entrega/inscricao.txt) e [Word atualizado com 22 perguntas](entrega/Entrega_Mostra_Virtual_PLN_Atualizada_V4_22_Perguntas.docx). O [Word anterior](entrega/Entrega_Mostra_Virtual_PLN.docx) foi preservado.
- Avaliação: [docs/AVALIACAO.md](docs/AVALIACAO.md), com dados e execuções em `evaluation/`.

## Equipe

| Integrante | Frente |
| --- | --- |
| Maria Eduarda Nascimento | Base e recuperação |
| Helena Maria da Luz | LLM e prompts |
| Carlos Eduardo Soler | Interface, integração e publicação |
| Pedro Scarelli | Avaliação e documentação |

## Dados e funcionamento

A base `backend/base.csv` contém **1.368 notícias** coletadas de portais do grupo Globo, com publicações entre **22/06/2026 e 05/10/2026**: jornalismo (472), entretenimento (453) e esporte (443). A auditoria encontrou zero campos vazios e zero duplicatas por ID, URL ou texto bruto. Todos os registros têm URL e data. O texto disponível é **título + subtítulo**, com média de 222,8 caracteres; não há corpo completo das reportagens.

O CSV é um retrato estático exportado das atividades anteriores. A aplicação não consulta o coletor nem busca notícias recentes na internet. O arquivo original é preservado; a preparação conserva o ID e a URL e descarta apenas entradas sem texto original/ID ou repetidas. Textos processados nunca substituem o original no contexto do modelo.

```text
Pergunta → recuperação TF-IDF → até 5 notícias com texto original
         → Google Gemini → validação do formato e referências → resposta + fontes
```

A busca `tfidf_simples` usa unigramas do campo `texto_processado` exportado da Unidade 3, sem enriquecimento de metadados. É uma referência lexical, não uma reprodução integral do notebook antigo. A busca `tfidf_hibrido` combina 50% palavras/bigramas, 25% lemas enriquecidos e 25% n-gramas de caracteres; usa editoria da URL, categoria e expansão lexical fixa. Mantivemos o híbrido como padrão após a avaliação exploratória.

Apenas notícias com similaridade de pelo menos **0,08** entram no contexto. O modelo recebe regras separadas da pergunta e das notícias e retorna JSON com `status`, `answer` e `cited_refs`. O servidor verifica formato, referências existentes e correspondência entre lista e citações. Uma recusa continua `insufficient` mesmo quando cita fontes. Essa validação **não comprova a sustentação semântica** de cada afirmação: isso exige avaliação qualitativa.

## Resultados medidos

Conjunto de 20 perguntas: seis diretas, seis paráfrases, quatro com múltiplas fontes e quatro sem resposta. Nas 16 perguntas respondíveis:

| Medida | TF-IDF simples | TF-IDF híbrido |
| --- | ---: | ---: |
| Pelo menos uma referência esperada entre as 5 primeiras | 12/16 (75%) | 14/16 (87,5%) |
| Cobertura média das referências esperadas | 75% | 87,5% |
| P@5 média no pool anotado | 25% | 27,5% |

As perguntas e os julgamentos foram elaborados/revisados por assistente a partir dos textos originais; precisam de conferência da equipe. A precisão usa o pool unido dos dois top-5. A cobertura usa referências esperadas, não um levantamento exaustivo de todas as notícias relevantes. O conjunto é pequeno e exploratório; os números não comprovam melhoria geral nem fidelidade do LLM. Resultados da geração e da verificação pública são registrados separadamente em `evaluation/` e no relatório.

Na rodada final de geração (V4), as 20 consultas públicas retornaram resposta da API: 14 com resposta e seis com informação insuficiente. As quatro perguntas negativas foram reconhecidas; duas perguntas respondíveis ficaram sem resposta porque a busca não encontrou a fonte esperada. A revisão qualitativa assistida aprovou fidelidade estrita em 18/20 respostas e detectou acréscimo de prenome não fornecido nos textos em duas respostas. Esse problema continua registrado como limitação, sem declarar fidelidade perfeita. A latência média observada nessa rodada foi de 1,194 s, sem incluir as pausas entre consultas. A comparação com V3 e seus denominadores está no relatório.

## Avaliação da Pessoa 4 incorporada do repositório

A pasta [`avaliacao/`](avaliacao/RELATORIO_AVALIACAO.md) contém o trabalho de Pedro Scarelli: 22 perguntas com gabarito, resultados de busca e geração e revisão descrita pelo responsável. Os arquivos originais foram preservados. Essa execução utilizou o prompt V2 e a implementação de recuperação então disponível; seus números não devem ser atribuídos à versão V4 nem comparados diretamente com o conjunto de 20 perguntas em `evaluation/`.

O reteste de recuperação feito em 07/12/2026 com esse conjunto e o código atual está em [`avaliacao/execucoes/integracao-2026-12-07/`](avaliacao/execucoes/integracao-2026-12-07/resumo_busca.csv). A referência simples obteve P@5 de 0,263 e Hit@5 de 0,625; o híbrido, 0,389 e 0,750. A geração das 22 perguntas foi reexecutada no site público com V4 em 07/12/2026; veja [a nova revisão](docs/AVALIACAO_V4_22_PERGUNTAS.md). A análise detalha por que esses números diferem dos históricos e não podem ser misturados aos do conjunto de 20 perguntas.

Na integração atual, foram mantidas as correções que tratam recusas com citações como `insufficient`, normalizam citações agrupadas e limitam afirmações de ausência aos textos recuperados. A referência `tfidf_simples` atual usa lemas sem o índice enriquecido; isso também exige identificar a versão ao comparar resultados antigos.

Para repetir a avaliação de 22 perguntas sem apagar as respostas e os julgamentos históricos:

```bash
python avaliacao/avaliar.py busca
python avaliacao/avaliar.py rag http://localhost:3000
```

As novas execuções são gravadas em subpastas de `avaliacao/execucoes/`; `--output` permite escolher uma pasta vazia. A pasta também contém um roteiro antigo, que não integra a entrega atual da modalidade B, conforme orientação da equipe de que não haverá apresentação.

## Nova geração V4 com as 22 perguntas

A execução pública retornou 22/22 consultas com HTTP 200: 11 respostas e 11 indicações de insuficiência. As seis perguntas negativas foram reconhecidas; cinco perguntas respondíveis ficaram sem resposta. A revisão assistida marcou 20 saídas como sustentadas e duas como parciais, com 52/56 ocorrências de citação plenamente sustentadas. Atendimento ao pedido foi classificado em 13 sim, quatro parciais e cinco não. Isso não equivale a revisão humana independente nem comprova melhoria global sobre V2.

Os dados e critérios estão em [`docs/AVALIACAO_V4_22_PERGUNTAS.md`](docs/AVALIACAO_V4_22_PERGUNTAS.md) e `avaliacao/execucoes/geracao-v4-22-2026-12-07/`. A latência média do cliente foi 2,340 s, incluindo rede e possível inicialização; o Google informou 36.119 tokens. Custo monetário não foi informado.

## Quadro de tecnologias

| Camada | Tecnologia | Uso |
| --- | --- | --- |
| Coleta anterior | TypeScript, Puppeteer, PostgreSQL | Formação do acervo no scrape-journal |
| Preparação e busca | Python, pandas, NumPy, scikit-learn | Auditoria, TF-IDF e similaridade do cosseno |
| Geração | Google Gemini API, google-genai, requests | Síntese com saída estruturada e referências |
| API | http.server e Vercel Python Functions | Endpoints compartilhados entre execução local e pública |
| Interface | React, TypeScript, Vite, Tailwind CSS | Pergunta, resposta, fontes e estados de erro |
| Verificação | unittest, Oxlint, Playwright, axe-core | Contratos, compilação, navegador e acessibilidade automática |
| Hospedagem | Vercel | Interface estática e funções Python |

### Abordagens do quadro exigido na Unidade 4

| Tecnologia ou abordagem | Utilizada | Aplicação ou justificativa |
| --- | --- | --- |
| LLMs e modelos de linguagem | Sim | Gemini sintetiza os textos recuperados e indica fontes. |
| Prompt engineering e saídas estruturadas | Sim | Prompts V1 a V4 e saída JSON com estado, resposta e referências validadas. |
| RAG e recuperação de informações | Sim | Busca no acervo e envio dos textos originais como contexto. |
| Agentes e integração com ferramentas | Não | O fluxo é fixo; o modelo não escolhe ações nem executa ferramentas. |
| Modelos locais ou quantizados | Não | A geração usa uma API; não houve execução ou avaliação local de modelos. |
| Processamento multimodal | Não | O processamento usa texto; a miniatura não é entrada do modelo. |
| Outras técnicas avançadas de PLN | Não | Não foram adicionadas abordagens avançadas além das anteriores. |

## Conclusões e próximos passos

O objetivo de consultar o acervo por perguntas, sintetizar respostas e permitir conferir fontes foi alcançado em uma aplicação pública. A busca híbrida foi mantida por sua cobertura no conjunto exploratório de 20 perguntas; a avaliação de 22 perguntas da Pessoa 4 acrescenta evidências com outros temas e deve ser interpretada com sua versão original. O LLM acrescenta a síntese, mas não explica o ganho de recuperação.

Continuam as limitações de textos curtos, paráfrases, amostras pequenas, dependência da API e detalhes gerados sem apoio no contexto. Os próximos passos são revisar os julgamentos com a equipe, usar novas perguntas para avaliação independente, estudar recuperação semântica e melhorar a detecção de afirmações sem suporte. Os testes não permitem prometer fidelidade perfeita.

## Executar localmente

Pré-requisitos: Python 3.12 e Node.js 24 com npm. Não é necessário configurar o PostgreSQL para usar esta aplicação.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp backend/.env.example backend/.env
npm ci
```

Preencha `GEMINI_API_KEY` em `backend/.env` com uma chave de projeto gratuito do [Google AI Studio](https://aistudio.google.com/apikey), sem ativar faturamento. Não coloque credenciais em variáveis `VITE_`, que são públicas.

```bash
# Terminal 1 — backend
python backend/server.py

# Terminal 2 — interface com proxy para o backend
npm run dev
```

Abra http://localhost:5173. Para servir a versão compilada com o próprio servidor Python:

```bash
npm run build
python backend/server.py
```

Nesse caso, abra http://localhost:3000. O modo fictício é opcional em desenvolvimento (`VITE_USE_MOCK=true` em `.env.local`) e fica desabilitado em qualquer build de produção.

## Configuração

| Variável | Local | Padrão / finalidade |
| --- | --- | --- |
| `GEMINI_API_KEY` | Servidor | Segredo do Google, obrigatório para gerar respostas |
| `GEMINI_MODEL` | Servidor | `gemini-3.5-flash-lite` |
| `PROMPT_VERSION` | Servidor | `v4`; `v1`, `v2` e `v3` preservados para comparação |
| `RETRIEVAL_METHOD` | Servidor | `tfidf_hibrido` ou `tfidf_simples` |
| `PORT` / `HOST` | Servidor local | `3000` / `0.0.0.0` |
| `CORS_ALLOW_ORIGIN` | Servidor | `*`; Vercel usa a mesma origem para interface e API |
| `VITE_API_BASE_URL` | Interface | Vazio: `/api` no mesmo domínio |
| `API_PROXY_TARGET` | Vite local | `http://localhost:3000` |
| `VITE_USE_MOCK` | Desenvolvimento | Só o valor `true` ativa dados fictícios em desenvolvimento |

Modelo configurado com temperatura 0,2, até 1.200 tokens de saída e timeout de 30 segundos, inclusive no SDK. Não há tentativas automáticas de repetir chamadas ao modelo. Uso gratuito depende da disponibilidade e da cota do projeto Google; não há garantia de atendimento contínuo. Nenhum recurso pago deve ser ativado para esta entrega.

## API

`GET /api/health` mostra estado da API, quantidade de notícias, período, modelo, método e presença de configuração da chave, sem revelar a credencial. Esse endpoint não testa a validade da chave nem chama o modelo.

`POST /api/ask` recebe:

```json
{"question":"Para qual marca João Hilbert desfilou na estreia internacional?","top_k":5}
```

`question` precisa ser texto com 1–500 caracteres após remover espaços nas pontas; `top_k` deve ser inteiro de 1 a 10 (padrão 5). A resposta contém `status` (`answered`, `insufficient`, `no_results`), `answer`, `sources` e `meta`. Cada fonte inclui ID original, referência local (`N1` etc.), título, trecho, categoria, data, URL, similaridade e indicação de citação. A similaridade não é uma probabilidade de a resposta estar correta.

Erros usam `error.code` e `error.message`; falhas do LLM também incluem as `sources` recuperadas para leitura direta. Códigos: `INVALID_QUESTION`, `SEARCH_FAILED`, `LLM_UNAVAILABLE`, `INVALID_RESPONSE`, `INTERNAL`. As exceções e credenciais não são devolvidas ao navegador.

## Publicar na Vercel gratuita

`vercel.json` configura build Vite e funções Python `api/ask.py` e `api/health.py`, que reaproveitam o mesmo servidor e índice da execução local. O CSV é incluído no pacote; o índice fica em memória e pode ser reutilizado enquanto a instância estiver ativa. Inicializações novas recalculam o índice.

1. Importe o repositório oficial na Vercel ou envie os arquivos locais com a CLI autenticada. Framework: Vite; raiz: diretório deste projeto; Node: 24; build: `npm run build`; saída: `dist`.
2. Use uma conta/plano gratuito e não ative complementos pagos.
3. Configure `GEMINI_API_KEY` como segredo em Production; configure também Preview se quiser testar uma prévia. `PROMPT_VERSION=v4` e `RETRIEVAL_METHOD=tfidf_hibrido` são os padrões.
4. Faça nova publicação após mudar variáveis de ambiente.
5. Confira `/api/health` e uma consulta real. O teste deve ser feito também sem login na Vercel, para confirmar o acesso público.

A publicação desta entrega é enviada diretamente da cópia local pelo acesso conectado à Vercel. Isso não envia automaticamente as alterações ao GitHub; o código local e a versão hospedada devem ser mantidos sincronizados em publicações futuras.

## Verificar e reproduzir

```bash
npm run build
npm run lint
python -m unittest discover -s tests -v
python evaluation/avaliar.py --output evaluation/resultados
```

Para geração real sem copiar a chave da Vercel para sua máquina:

```bash
python evaluation/avaliar.py --llm --endpoint https://scrape-journal-web.vercel.app --output evaluation/nova-execucao
```

Essa opção avalia a recuperação dos dois métodos localmente e a geração do método híbrido no servidor público. Com `--llm` sem `--endpoint`, usa a chave local e gera para ambos os métodos. São chamadas reais, sujeitas à cota; as revisões qualitativas não são preenchidas automaticamente como se fossem julgamentos humanos. Use nova pasta para preservar uma execução anterior.

Para a verificação visual automatizada, com o servidor local em execução e a interface compilada:

```bash
npx playwright install chromium
npm run test:ui
```

`TEST_BASE_URL` permite verificar o site público. O teste registra telas reais, ausência de rolagem horizontal em 390 e 1440 px, erros JavaScript e verificações automáticas WCAG A/AA. Também usa respostas de teste isoladas para conferir os estados da interface; elas não são resultados de geração do modelo.

## Limitações e uso de IA

Os textos curtos limitam os detalhes possíveis. Busca lexical pode falhar em paráfrases sem palavras em comum; notícias parecidas não necessariamente respondem à pergunta. O limiar é uma heurística e não foi calibrado como probabilidade. As respostas e a classificação de insuficiência são geradas por modelo e podem errar. Confira sempre o texto e a data das fontes.

As perguntas e notícias recuperadas são enviadas ao Google. Evite incluir informações pessoais. A chave permanece no servidor e não é solicitada ao visitante. O acervo é material jornalístico de terceiros; IDs e links permitem conferir sua origem e não transferem direitos sobre o conteúdo.

O projeto usa Google Gemini para síntese com fontes. Houve assistência de IA na implementação, correções, documentação, elaboração de perguntas e revisão qualitativa. Prompts V1, V2, V3 e V4 estão preservados em `backend/gerador_rag.py`; detalhes de evolução, procedimentos e limites constam em [docs/USO_DE_IA.md](docs/USO_DE_IA.md).


## Pendências após a integração de 7 de dezembro de 2026

- Enviar os commits locais ao repositório oficial para disponibilizar código, documentação e resultados à equipe.
- Publicar a versão integrada na Vercel para incluir o novo tratamento de restrição de saldo HTTP 402; esta integração local não executa uma nova publicação.
- Conferir com a equipe os julgamentos assistidos, inclusive os da nova rodada V4 de 22 perguntas. As saídas brutas e a revisão foram salvas separadamente, sem alterar os registros históricos.
- Conferir e realizar a submissão na plataforma da disciplina com o link público e a miniatura. O documento Word local já contém o link do repositório preenchido pela equipe.

O quadro de abordagens da Unidade 4 e as conclusões agora também constam neste README. Não é necessário criar pôster, slides ou roteiro para a entrega atual da modalidade B sem apresentação.
