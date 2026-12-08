# Geração e prompts

Google Gemini pelo servidor; modelo padrão `gemini-3.5-flash-lite`. Configuração em `backend/.env` local ou variáveis da Vercel, nunca em `VITE_`. O visitante não informa chave.

`gerar_resposta_rag` recebe pergunta e notícias recuperadas. Filtra cada notícia abaixo de 0,08, separa regras, pergunta e contexto e solicita saída JSON. Os identificadores locais (`N1`, etc.) correspondem às notícias originais por ID e URL. O prompt padrão V4 exige `status`, `answer` e `cited_refs`; V1 e V2 permanecem no código.

Temperatura 0,2; até 1.200 tokens; timeout 30 segundos no SDK e no REST. Uma chamada por consulta, sem repetição automática. Uso de tokens é preservado quando informado pelo fornecedor; custo não é inventado quando indisponível.

O servidor valida estrutura e referências e mantém `insufficient` em recusas com citações. Saída inválida não é apresentada como resposta fundamentada. Falhas, cota e timeout preservam as notícias para leitura direta. Essa validação não garante fidelidade semântica; a avaliação qualitativa examina o texto de cada fonte.

Copie `.env.example` para `.env`, configure a chave e execute `python backend/server.py`. Para testar sem copiar a chave da Vercel: `python evaluation/avaliar.py --llm --endpoint https://scrape-journal-web.vercel.app --output evaluation/execucao-publica`.

Veja o README geral e `docs/USO_DE_IA.md` para reprodução e registro dos prompts.
