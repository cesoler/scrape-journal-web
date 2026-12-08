# Base e recuperação

O CSV contém 1.368 registros, 13 campos, títulos/subtítulos originais e versões processadas. `texto_bruto`, `id`, `canonical_url`, `categories` e `published_at` preservam o vínculo com a coleta. A auditoria reproduzível está em `evaluation/resultados/auditoria.json`.

`RecuperadorNoticias.buscar_noticias(pergunta, k=5, metodo="tfidf_hibrido")` devolve ID, referência local, título, texto original completo disponível, categoria, link, data e similaridade. Não confundir esse texto disponível com o corpo integral da reportagem.

`tfidf_simples`: unigramas do `texto_processado`, sem enriquecimento. `tfidf_hibrido`: palavras/bigramas (50%), lemas (25%) e caracteres (25%), com categoria/editoria e expansão lexical fixa. O método simples foi corrigido para deixar de reutilizar o índice enriquecido; é uma referência inspirada na Unidade 3, não uma reprodução integral do notebook.

Não se substitui texto original ausente por texto processado. Entradas vazias e duplicatas são descartadas mantendo a primeira ocorrência, sem renumerar IDs. Consulta vazia, só com palavras-meta, ou sem termos correspondentes retorna lista vazia. Métodos desconhecidos e k fora de 1–10 são rejeitados.

Exemplo sem chave de API:

```bash
python backend/recuperador.py
python evaluation/avaliar.py
```

Resultados, critérios e limitações: `docs/AVALIACAO.md` e `evaluation/`.
