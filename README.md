# scrape-journal — Assistente de Notícias com RAG

Aplicação web de **Geração Aumentada por Recuperação (RAG)** construída como continuidade do projeto **scrape-journal** (Unidades 2, 3 e 4 — PLN 2026).

O sistema permite que qualquer pessoa faça perguntas em linguagem natural sobre o acervo de notícias coletado pelo grupo, recupere as notícias mais relacionadas e receba uma síntese gerada por um LLM com **citação explícita das fontes (`[N1]`, `[N2]`…)** e links para conferência.

> **Execução:** local (ver [Passo a Passo](#passo-a-passo-para-instalar-e-executar-localmente)). O projeto não foi publicado, para não expor a chave da API do Gemini.  
> **Repositório:** https://github.com/cesoler/scrape-journal-web

---

## Equipe e Divisão de Responsabilidades

| Integrante | Frente | Responsabilidades principais |
| :--- | :--- | :--- |
| **Maria Eduarda Nascimento** | **Pessoa 1** — Base e recuperação | Auditoria e limpeza do CSV, preservação do texto original, estratégia de recuperação (`tfidf_hibrido` e referência `tfidf_simples`) e função `buscar_noticias`. |
| **Helena Maria da Luz** | **Pessoa 2** — LLM e prompts | Integração com a Google Gemini API (`gemini-3.5-flash-lite`), montagem do contexto `[N1]`–`[N5]`, versionamento e refinamento de prompts, validação de citações e tratamento de falhas. |
| **Carlos Eduardo Soler** | **Pessoa 3** — Interface e publicação | Aplicação web (React + TypeScript + Tailwind), integração com `/api/ask`, exibição de citações clicáveis e cards de fontes, responsividade e publicação. |
| **Pedro Scarelli** | **Pessoa 4** — Avaliação e documentação | Conjunto de perguntas de teste, comparação da recuperação, avaliação de fidelidade/citações, análise de acertos/erros e roteiro de apresentação. |

---

## Como Funciona o Fluxo RAG

```text
Pergunta do usuário
   ↓
Busca no acervo (Pessoa 1 — backend/recuperador.py)
   ↓
Top-5 notícias recuperadas com texto original e metadados ([N1]..[N5])
   ↓
Geração condicionada ao contexto (Pessoa 2 — backend/gerador_rag.py + Gemini API)
   ↓
Resposta com citações clicáveis + cards das fontes na interface (Pessoa 3 — src/)
```

Se nenhuma notícia atingir relevância mínima no acervo (`similaridade < 0.08`), o sistema informa que não encontrou base suficiente sem acionar o LLM. Quando notícias são recuperadas mas não sustentam a resposta (por exemplo, acontecimentos posteriores à coleta), o modelo recusa inventar dados e sinaliza o limite do acervo (`status: "insufficient"`).

---

## Base de Dados (`backend/base.csv`)

- **Origem:** Notícias coletadas do portal Globo.com (G1, GE, Gshow, O Globo, Extra, AutoEsporte) nas etapas anteriores do *scrape-journal*.
- **Volume:** **1.368 notícias únicas** (zero nulos e zero duplicatas após validação defensiva por `id`, `canonical_url` e `texto_bruto`).
- **Período coberto:** **22/06/2026 a 05/10/2026** (acervo histórico — não realiza buscas em notícias recentes na internet).
- **Categorias:** `jornalismo` (472), `entretenimento` (453) e `esporte` (443).
- **Escopo textual:** A base contém **títulos e subtítulos originais** concatenados em `texto_bruto` (média de 223 caracteres; 100% com `canonical_url` e `published_at`). O texto original é preservado intacto para o LLM e para os cards da interface, enquanto colunas pré-processadas (`texto_limpo`, `texto_processado`) são usadas apenas no cálculo de similaridade.

Mais detalhes em [`backend/README_PESSOA1.md`](backend/README_PESSOA1.md).

---

## Técnicas Utilizadas

### 1. Recuperação de Notícias (Pessoa 1 — `backend/recuperador.py`)
Reaproveitamos a busca por **TF-IDF + Similaridade do Cosseno** da Unidade 3 (`metodo="tfidf_simples"`, mantido como linha de base para avaliação) e desenvolvemos a estratégia **`tfidf_hibrido`** (padrão):
- **Filtro de stopwords e termos-meta de pergunta** (`"quais"`, `"notícias"`, `"base"`, `"falam"`, `"sobre"`), focando o vetor apenas no tema consultado;
- **Enriquecimento do índice com editorias da URL** (ex.: `/economia/`, `/futebol/selecao-brasileira/`) e categoria, sem alterar o texto original enviado ao LLM;
- **Combinação ponderada:** `50%` TF-IDF de palavras/bigramas (`ngram_range=(1, 2)`) + `25%` TF-IDF de lemas da Unidade 3 (`texto_processado`) + `25%` TF-IDF de n-gramas de caracteres (`char_wb`, 4–5) para capturar variações morfológicas (ex.: *contratações* ↔ *contratar*).

### 2. LLM e Engenharia de Prompts (Pessoa 2 — `backend/gerador_rag.py`)
- **Fornecedor / Modelo:** Google AI Studio — **Google Gemini API (`gemini-3.5-flash-lite`)**, acesso via API no plano gratuito (*Free Tier*), com `temperature = 0.2`, `max_output_tokens = 600` e `timeout = 30s`.
- **Limites e custos:** Gratuito no *Free Tier*, sujeito a limites temporários de requisições por minuto (RPM) e por dia (RPD). Falhas `HTTP 429`, timeout, erro de autenticação ou indisponibilidade são tratados sem derrubar a aplicação (`LLM_UNAVAILABLE`).
- **Separação de camadas:** `system_instruction` (regras permanentes), `<PERGUNTA_DO_USUARIO>` e `<NOTICIAS_CONTEXTO>` com cada notícia identificada por `[N1]`–`[N5]` e tratada estritamente como dado (proteção contra *prompt injection*).
- **Evolução documentada dos prompts:**
  - **V1 (`PROMPT_SISTEMA_V1`):** Versão inicial concisa baseada no enunciado.
  - **V2 (`PROMPT_SISTEMA_V2`):** Adicionou guardrails explícitos contra os 4 riscos do trabalho (inventar detalhes além de títulos/subtítulos, citar fontes indevidas, usar conhecimento externo e ignorar perguntas sem resposta) + validação por regex em `extrair_fontes_citadas()`.
  - **Ajuste de formato na V2 (pós-teste na interface):** Nos primeiros testes integrados, o modelo devolvia listas com Markdown cru (`* **[N1]** ...`), que ficavam pouco legíveis em parágrafos corridos e repetiam notícias do mesmo tema. Refinamos a regra de estilo para **síntese fluida em 1–2 parágrafos sem Markdown** (agrupando fontes relacionadas como `[N1][N4]`), adicionamos limpeza defensiva (`limpar_markdown_resposta`) e suporte a múltiplos parágrafos em `src/components/AnswerText.tsx`.

Mais detalhes em [`backend/README_PESSOA2.md`](backend/README_PESSOA2.md).

---

## Quadro de Tecnologias

| Camada | Tecnologia | Uso no projeto |
| :--- | :--- | :--- |
| **Dados e PLN (Pessoa 1)** | Python 3, Pandas, NumPy, scikit-learn | Carregamento/limpeza do CSV, vetorização TF-IDF híbrida e similaridade do cosseno. |
| **LLM e RAG (Pessoa 2)** | Google Gemini API (`gemini-3.5-flash-lite`), `google-genai` / `requests` | Geração de respostas ancoradas no contexto `[N1]`–`[N5]` e validação de citações. |
| **Back-end HTTP** | Python `http.server.ThreadingHTTPServer` | API REST (`GET /api/health`, `POST /api/ask`), CORS e leitura de `.env` sem expor chaves. |
| **Front-end (Pessoa 3)** | React 19, TypeScript, Vite 8, Tailwind CSS v4, CVA | Interface responsiva, citações clicáveis, cards de fontes e tratamento de estados. |
| **Qualidade / Linting** | TypeScript (`tsc`), Oxlint | Verificação estática e build de produção do front-end. |
| **Avaliação (Pessoa 4)** | Python (`avaliacao/avaliar.py`) | P@5, Hit@5 e MRR dos dois métodos de busca e coleta das respostas do RAG (back-end local) para avaliação manual. |

---

## Exemplos Reais de Perguntas e Respostas

**1. Pergunta com síntese de múltiplas fontes (`status: "answered"`):**
- *Pergunta:* *"Quais notícias falam sobre moda?"*
- *Resposta gerada (`gemini-3.5-flash-lite`, prompt V2):*  
  > "O acervo traz diversas notícias relacionadas ao universo da moda, destacando eventos internacionais e tendências. Bruna Marquezine e Shawn Mendes marcaram presença na fila A de um desfile de grife durante a Semana de Moda de Milão, na Itália, acompanhados por Anne Hathaway [N1][N4]. No mesmo evento internacional, João Hilbert, filho de Fernanda Lima e Rodrigo Hilbert, fez sua estreia nas passarelas internacionais desfilando para a marca Gucci [N2].  
  > Além disso, o festival Rock in Rio teve a calcinha em destaque, figurando como uma tendência de moda, além de servir como segredo ou presente durante o evento [N3]. Por fim, a tenista Bia Haddad comentou sobre sua relação com a moda em meio a uma pausa na carreira e aos preparativos para o casamento [N5]."

**2. Pergunta sobre acontecimento futuro / pós-coleta (recusa fiel ao acervo):**
- *Pergunta:* *"Quem venceu a Copa do Mundo de 2030?"*
- *Resposta gerada:*  
  > "Com base no acervo do projeto scrape-journal (período de 22/06/2026 a 05/10/2026), não é possível responder quem venceu a Copa do Mundo de 2030, pois o evento é futuro em relação ao acervo e não há informações sobre o seu vencedor. O acervo traz apenas menções de que a competição ocorrerá no futuro (citando o contrato do técnico Ancelotti com a seleção brasileira até 2030 [N1] e obras de estádios candidatos a sediar a final [N2]), mas nenhum dado sobre o desfecho do torneio."

---

## Passo a Passo para Instalar e Executar Localmente

Siga esta ordem para rodar o assistente completo (**Back-end Python + Front-end React**) na sua máquina:

### Pré-requisitos
- **Git** instalado
- **Python 3.10+** instalado (`python3 --version`)
- **Node.js 20+ e npm** instalados (`node --version` e `npm --version`) — caso não tenha no macOS, instale em https://nodejs.org ou via `brew install node`

---

### Passo 1 — Clonar o repositório
```bash
git clone https://github.com/cesoler/scrape-journal-web.git
cd scrape-journal-web
```

### Passo 2 — Gerar sua chave gratuita da API do Google Gemini
1. Acesse https://aistudio.google.com/apikey e faça login com uma conta Google.
2. Clique em **Create API key** e copie a chave gerada.

### Passo 3 — Configurar o Back-end (Pessoa 1 + Pessoa 2)
1. Instale as bibliotecas Python necessárias:
   ```bash
   pip install -r backend/requirements.txt
   ```
2. Crie o arquivo de configuração local a partir do modelo:
   ```bash
   cp backend/.env.example backend/.env
   ```
3. Abra o arquivo `backend/.env` e cole sua chave do Passo 2:
   ```env
   GEMINI_API_KEY=cole_sua_chave_real_aqui
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
   > **Atenção:** o arquivo `backend/.env` está bloqueado no `.gitignore` para garantir que sua chave **nunca** seja enviada ao GitHub nem exposta no navegador.

### Passo 4 — Subir o servidor Back-end (Terminal 1)
Na raiz do projeto, execute:
```bash
python3 backend/server.py
```
Você deverá ver no terminal:
```text
Servidor RAG scrape-journal rodando em http://0.0.0.0:3000
  - Base carregada: 1368 notícias (tfidf_hibrido)
  - Modelo LLM:     gemini-3.5-flash-lite (prompt v2)
  - API Key pronta: SIM
  - Endpoints:      GET /api/health | POST /api/ask
```
Deixe este terminal aberto rodando!

### Passo 5 — Configurar e subir o Front-end (Terminal 2)
Abra uma **segunda aba do terminal** na raiz do projeto (`scrape-journal-web`) e rode:
1. Instale as dependências do React:
   ```bash
   npm install
   ```
2. Crie o arquivo `.env.local` apontando para o back-end real (desativando o modo mock):
   ```bash
   cp .env.example .env.local
   ```
   Abra `.env.local` e garanta que esteja assim:
   ```env
   VITE_USE_MOCK=false
   API_PROXY_TARGET=http://localhost:3000
   ```
3. Inicie o servidor de desenvolvimento do front-end:
   ```bash
   npm run dev
   ```

### Passo 6 — Abrir no navegador e testar
1. Acesse **http://localhost:5173** no navegador.
2. Digite uma pergunta (ex.: *"Quais notícias da base falam sobre contratações no futebol?"* ou *"Quais notícias falam sobre moda?"*) e clique em consultar.
3. Confira a resposta sintetizada com os badges clicáveis `[N1]`, `[N2]` e os cards das notícias recuperadas logo abaixo.
4. *(Opcional)* Para verificar se a API está respondendo direto pelo terminal:
   ```bash
   curl -s http://localhost:3000/api/health
   ```

Outros scripts úteis do front-end: `npm run build` (gera build de produção em `dist/`), `npm run preview` e `npm run lint`.

> **Modo Mock (opcional, sem back-end ou sem chave de API):** se quiser visualizar apenas a interface com notícias fictícias, defina `VITE_USE_MOCK=true` no `.env.local` e rode apenas `npm run dev`.

---

## Variáveis de Ambiente (Mock × Back-end Real)

| Arquivo / Variável | Uso |
| :--- | :--- |
| `backend/.env` → `GEMINI_API_KEY` | Chave secreta da Google Gemini API (fica **somente no back-end**). |
| `backend/.env` → `GEMINI_MODEL` | Modelo Gemini utilizado (padrão: `gemini-3.5-flash-lite`). |
| `.env.local` → `VITE_USE_MOCK` | `false` chama o back-end real. Ausente/outro valor usa `src/api/mock.ts`. |
| `.env.local` → `VITE_API_BASE_URL` | URL do back-end em produção. Vazio = mesma origem (`/api`). |
| `.env.local` → `API_PROXY_TARGET` | Destino do proxy `/api` no `npm run dev` (padrão: `http://localhost:3000`). |

---

## Contrato HTTP da API (`src/api/types.ts`)

`POST /api/ask`

```json
{ "question": "Quais notícias falam sobre contratações no futebol?", "top_k": 5 }
```

Resposta `200`:

```json
{
  "status": "answered",
  "answer": "A base registra a contratação de um atacante [N1] e a renovação de um volante [N2].",
  "sources": [
    {
      "ref": "N1",
      "news_id": "524",
      "title": "Saiba o que esperar do Vasco na última semana da janela de transferências",
      "subtitle": null,
      "excerpt": "Período de contratações fecha na sexta-feira, e clube tem pendências no mercado",
      "category": "esporte",
      "url": "https://ge.globo.com/...",
      "published_at": "2026-09-07",
      "score": 0.271,
      "cited": true
    }
  ],
  "meta": {
    "model": "gemini-3.5-flash-lite",
    "retrieval_method": "tfidf_hibrido",
    "elapsed_ms": 1270
  }
}
```

- `status`: `answered` | `insufficient` (notícias recuperadas não sustentam resposta) | `no_results` (nenhuma notícia atingiu similaridade mínima).
- Erro (`4xx`/`5xx`): `{ "error": { "code": "LLM_UNAVAILABLE" | "SEARCH_FAILED" | "INVALID_QUESTION" | "INTERNAL", "message": "..." } }`.

---

## Avaliação (Pessoa 4)

Detalhes, gabarito e análise completa em [`avaliacao/RELATORIO_AVALIACAO.md`](avaliacao/RELATORIO_AVALIACAO.md). Roteiro da apresentação em [`avaliacao/ROTEIRO_APRESENTACAO.md`](avaliacao/ROTEIRO_APRESENTACAO.md).

22 perguntas de teste (diretas, paráfrases, múltiplas fontes, armadilha, sem resposta, posteriores à coleta e fora do tema), escritas antes de ajustar o sistema. As perguntas de exemplo do plano ficaram de fora porque a busca híbrida foi ajustada com elas.

| Busca (top-5) | P@5 | Hit@5 | MRR |
| :--- | :---: | :---: | :---: |
| `tfidf_simples` (Unidade 3) | 0,358 | 0,750 | 0,604 |
| `tfidf_hibrido` (padrão) | 0,389 | 0,750 | 0,635 |

- A busca híbrida melhora pouco: mais notícias do tema no top-5, mas encontra a resposta nas mesmas perguntas que o método antigo.
- Perguntas diretas: a resposta veio em 1º lugar em todas. Paráfrases ("estendeu o vínculo" × "renovação") são o ponto fraco da busca lexical.
- O limiar de 0,08 não barra nenhuma pergunta (até "receita de bolo" pontua 0,132), então a recusa depende do prompt.

| Resposta gerada (22 perguntas, back-end local) | Resultado |
| :--- | :--- |
| Citações corretas | 78 de 78 |
| Conhecimento externo | 0 de 22 |
| Recusas corretas em perguntas sem resposta | 6 de 6 |
| Resposta correta para o usuário | 15 sim, 5 parcial, 2 não |
| Tempo médio (busca + LLM) | 1,25 s |

- Os erros vêm da busca: quando a notícia certa não é recuperada, o modelo afirma que "o acervo não traz" a informação. Correção sugerida para o prompt: falar das "notícias recuperadas", não do acervo inteiro.
- As 6 recusas corretas saíram com `status: "answered"`.
- `extrair_fontes_citadas()` não reconhece citações no formato `[N2, N3]`, então a interface pode marcar como "não citada" uma fonte que foi citada.

```bash
python3 avaliacao/avaliar.py busca   # recuperação, sem chave
python3 avaliacao/avaliar.py rag     # RAG completo (com python3 backend/server.py rodando)
```

---

## Limitações Conhecidas

- **Acervo estático:** Contém apenas 1.368 notícias coletadas entre 22/06/2026 e 05/10/2026; fatos posteriores não constam na base.
- **Textos curtos:** A base armazena títulos e subtítulos (não o corpo completo das reportagens), limitando o nível de detalhe que o assistente pode afirmar.
- **Busca lexical híbrida:** Apesar de enriquecida com lemas, `char_wb` e editorias da URL, consultas muito abstratas sem sobreposição lexical podem ter menor revocação do que embeddings densos.
- **Dependência de API externa:** O plano gratuito do Gemini possui limites de taxa (`429`), podendo exigir nova tentativa em momentos de uso intenso. Projetos com créditos pré-pagos param de responder (`402`) quando o saldo acaba.
- **Limiar de relevância:** Na prática, o limiar de 0,08 não filtra perguntas fora do tema (ver avaliação); quem reconhece a falta de informação é o prompt.
- **Campo `status`:** `insufficient` só aparece quando a resposta não cita nenhuma fonte. Uma recusa que cita as notícias encontradas sai como `answered`.

---

## Estrutura do Repositório

```text
backend/
  base.csv             acervo de 1.368 notícias (Pessoa 1)
  recuperador.py       preparação dos dados e busca TF-IDF híbrida/simples (Pessoa 1)
  gerador_rag.py       integração Gemini API, prompts V1/V2 e validação de citações (Pessoa 2)
  server.py            servidor HTTP (/api/health e /api/ask) no contrato de src/api/types.ts
  requirements.txt     dependências Python do back-end
  .env.example         modelo de variáveis de ambiente (sem chaves)
  README_PESSOA1.md    documentação detalhada da Pessoa 1
  README_PESSOA2.md    documentação detalhada da Pessoa 2
avaliacao/             perguntas de teste, script, resultados, relatório e roteiro (Pessoa 4)
src/
  api/                 contrato (types), client HTTP, mock, erros
  hooks/               useAsk: estado da consulta (idle/loading/success/error)
  components/          formulário, resposta com citações clicáveis, cards de fontes, seções institucionais
    ui/                primitivos (Button, Card, Badge, Notice); variantes CVA em ui/variants.ts
  lib/cn.ts            clsx + tailwind-merge
  index.css            Tailwind + tokens de cor (@theme), com tema escuro
  config/              nome do projeto, integrantes, link do repositório, exemplos
```
