# Roteiro da Apresentação: scrape-journal, Assistente com RAG

Duração sugerida: **10 a 12 minutos**, todos os quatro falando. Ter abertos: a aplicação rodando localmente (`python3 backend/server.py` + `npm run dev`, em http://localhost:5173), o repositório e `avaliacao/resultados_busca.csv`.

| # | Tempo | Quem | Conteúdo | Mostrar na tela |
| :-: | :-: | :--- | :--- | :--- |
| 1 | 1 min | Pedro | **Problema e continuidade.** Unidade 2: coleta das notícias. Unidade 3: busca TF-IDF que só devolvia notícias. Unidade 4: transformar a busca num assistente que responde citando as fontes. Fluxo: pergunta → busca → notícias → LLM → resposta. | Seção "Como funciona" da aplicação |
| 2 | 2 min | Maria Eduarda | **Base e recuperação.** 1.368 notícias (22/06 a 05/10/2026), só título e subtítulo, sem nulos nem duplicatas. Texto original preservado para o LLM. Busca híbrida: palavras/bigramas, lemas, n-gramas de caracteres e editoria da URL. | `backend/README_PESSOA1.md`, saída de `python3 backend/recuperador.py` |
| 3 | 2,5 min | Helena | **LLM e prompt.** Gemini (`gemini-3.5-flash-lite`), temperatura 0,2. Contexto com [N1]–[N5] e separação regras / pergunta / notícias (proteção contra prompt injection). Evolução V1 → V2: regras contra inventar, citar errado, usar conhecimento externo e responder o que não está na base; ajuste de formato (sem Markdown). | Trecho do `PROMPT_SISTEMA_V2` |
| 4 | 2,5 min | Carlos | **Interface e demonstração ao vivo.** 1) Pergunta direta: "Como foi o casamento de Ana Hickmann e Edu Guedes?", clicar num [N#]. 2) Pergunta sem resposta: "Quem foi o campeão do Brasileirão 2026?". 3) Mostrar o layout responsivo (janela estreita). | Aplicação local |
| 5 | 3 min | Pedro | **Avaliação.** 22 perguntas escritas antes de ajustar o sistema; as perguntas de exemplo ficaram de fora porque a busca foi ajustada com elas. Busca: híbrida P@5 0,389 × 0,358, Hit@5 igual (0,75), ou seja, melhora pequena. Falhas típicas: paráfrases ("estendeu o vínculo" ≠ "renovação"). O limiar 0,08 não filtra nada: até "receita de bolo" passa com 0,132, então quem recusa é o prompt. Geração (rodada local): 78 de 78 citações corretas, nenhum uso de conhecimento externo, 6 de 6 recusas corretas, 1,25 s em média. O principal erro: quando a busca falha, o modelo diz que "o acervo não traz" a informação (Q09: a notícia do implante cerebral existe). Mostrar Q16 (armadilha superada) e Q09 (erro). | `RELATORIO_AVALIACAO.md`, seções 2 e 4 |
| 6 | 1 min | Pedro | **Limitações e próximos passos.** Acervo estático e só com títulos; busca lexical (próximo passo: embeddings); dependência de uma API externa (créditos e limites); avaliação com um único anotador. | Seção "Limitações" do README |

## Plano B para a demonstração

Se a API do Gemini falhar ao vivo (créditos ou limite por minuto), a aplicação mostra a mensagem de erro em vez da resposta. Nesse caso:
- mostrar as respostas já salvas em `avaliacao/respostas_rag.json`;
- ou trocar a chave em `backend/.env` e reiniciar `python3 backend/server.py`.

## Perguntas que a banca pode fazer

- **"O RAG é melhor que a busca antiga?"** São coisas diferentes: a busca entrega notícias, o RAG acrescenta uma síntese. Avaliamos as duas separadamente. A recuperação melhorou pouco; o ganho do RAG está na síntese com fontes e no reconhecimento do que não consta na base.
- **"Como sabem que o modelo não inventa?"** Temperatura baixa, prompt V2, validação das citações por regex e conferência manual de cada citação no conjunto de teste.
- **"Por que não embeddings?"** A busca lexical reaproveita a Unidade 3 e é explicável. Os erros de paráfrase da avaliação mostram onde embeddings ajudariam.
