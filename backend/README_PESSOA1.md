# Entrega da Pessoa 1 — Organização da Base e Recuperação de Notícias (RAG)

**Responsável:** Maria Eduarda Nascimento

Este módulo prepara a base de notícias do projeto **scrape-journal** e fornece a função de recuperação `buscar_noticias(pergunta, k=5)` usada pelo módulo do LLM ([gerador_rag.py](gerador_rag.py)) e pela API ([server.py](server.py)).

## 1. Diagnóstico e Campos da Base (`base.csv`)

- **Total de registros:** 1.368 notícias únicas (sem registros nulos ou duplicados após validação defensiva).
- **Período coberto:** `22/06/2026` a `05/10/2026`.
- **Categorias:** `jornalismo` (472), `entretenimento` (453) e `esporte` (443).
- **Escopo textual:** Títulos e subtítulos originais concatenados em `texto_bruto` (média de 223 caracteres), preservados integralmente para leitura pelo LLM.

| Campo no CSV | Campo na Busca / API | Uso no RAG |
| :--- | :--- | :--- |
| `id` | `id` / `news_id` | Identificador único da notícia original. |
| `texto_bruto` | `titulo` + `texto` (`excerpt`) | Texto original intacto enviado ao LLM e exibido na interface. |
| `categories` | `categoria` | Normalizado de lista JSON (`["esporte"]`) para string (`"esporte"`). |
| `canonical_url` | `link` / `url` | Link clicável da notícia (100% preenchido) + extração de editoria para o índice. |
| `published_at` | `data_publicacao` / `published_at` | Data de publicação da notícia. |
| `texto_limpo` / `texto_processado` | *(uso interno)* | Indexação lexical/lemática sem alterar o texto original. |

## 2. Método de Recuperação Utilizado

Reaproveitamos a similaridade do cosseno com TF-IDF da Unidade 3 (`metodo="tfidf_simples"`, mantido como referência para comparação da Pessoa 4) e criamos a estratégia **`tfidf_hibrido`** (padrão):

1. **Remoção de stopwords e termos-meta de pergunta** (`"quais"`, `"notícias"`, `"base"`, `"falam"`, `"sobre"`), evitando peso indevido em palavras estruturais da pergunta.
2. **Enriquecimento com editorias da URL** (ex.: `/economia/`, `/futebol/selecao-brasileira/`) e categoria apenas no índice de busca, sem alterar o texto enviado ao LLM.
3. **Combinação ponderada:** 50% TF-IDF de palavras/bigramas + 25% TF-IDF de lemas (`texto_processado`) + 25% TF-IDF de n-gramas de caracteres (`char_wb` 4–5) para lidar com variações morfológicas.

## 3. Exemplo de Execução

```bash
python3 backend/recuperador.py
```
