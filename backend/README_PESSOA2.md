# Entrega da Pessoa 2 — Integração com o LLM e Elaboração dos Prompts (RAG)

**Responsável:** Helena Maria da Luz

Este módulo recebe a pergunta do usuário e as notícias recuperadas pela Pessoa 1 ([recuperador.py](recuperador.py)), monta o contexto com identificadores `[N1]..[N5]`, consulta o LLM e devolve a resposta acompanhada das fontes efetivamente citadas.

## 1. Modelo Escolhido, Acesso, Custos e Limites

| Item | Definição |
| :--- | :--- |
| **Fornecedor** | Google AI Studio — **Google Gemini API** |
| **Modelo** | `gemini-3.5-flash-lite` (configurável via `GEMINI_MODEL`) |
| **Tipo de acesso** | **Via API** (`google-genai` SDK oficial, com fallback HTTP via `requests`) |
| **Custos** | **Gratuito (*Free Tier*)** no Google AI Studio |
| **Limites** | Sujeito a limites de requisições por minuto (RPM) e por dia (RPD) do plano gratuito, com tratamento explícito de erro `HTTP 429` e indisponibilidade (`LLM_UNAVAILABLE`). |
| **Parâmetros** | `temperature = 0.2`, `max_output_tokens = 600`, `timeout = 30s`, `limiar_similaridade = 0.08`. |

## 2. Prompt Utilizado e Evolução (V1 → V2)

O módulo separa explicitamente `system_instruction` (regras do assistente), `<PERGUNTA_DO_USUARIO>` e `<NOTICIAS_CONTEXTO>` (tratadas estritamente como dados).

- **V1 (`PROMPT_SISTEMA_V1`):** Versão inicial concisa baseada no enunciado.
- **V2 (`PROMPT_SISTEMA_V2` — padrão):** Versão refinada com 6 regras explícitas para mitigar os 4 riscos avaliados no projeto:
  1. Proíbe inventar detalhes ou desfechos ausentes em títulos/subtítulos;
  2. Exige citação imediata `[N1]`, `[N2]` por afirmação + validação por regex em `extrair_fontes_citadas()`;
  3. Deixa claro o recorte temporal do acervo (`22/06/2026 a 05/10/2026`) e proíbe conhecimento externo;
  4. Combina limiar prévio de similaridade (`< 0.08`) com instrução de recusa clara para perguntas sem resposta;
  5. Proteção contra *prompt injection* via delimitadores `<NOTICIAS_CONTEXTO>`;
  6. **Ajuste de estilo pós-teste na interface:** Proíbe Markdown cru (`*`, `**`, listas mecânicas) e orienta síntese fluida em até 2 parágrafos agrupando fontes do mesmo tema (`[N1][N4]`), complementado por `limpar_markdown_resposta()`.

## 3. Configuração Segura (Sem Chaves no Repositório)

Nunca versione chaves de API. Copie `backend/.env.example` para `backend/.env` (ignorado pelo `.gitignore`) e informe sua chave gratuita do [Google AI Studio](https://aistudio.google.com/apikey):

```bash
cp backend/.env.example backend/.env
# Edite backend/.env e preencha GEMINI_API_KEY=...
```

Ou defina diretamente no terminal antes de subir o servidor:

```bash
export GEMINI_API_KEY="sua-chave-aqui"
python3 backend/server.py
```
