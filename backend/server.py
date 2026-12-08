# -*- coding: utf-8 -*-
"""
Servidor HTTP do Back-end RAG (Integração Pessoa 1 + Pessoa 2 -> Front-end Pessoa 3)
Projeto: scrape-journal-web (Unidade 4)

Implementa exatamente o contrato definido em `src/api/types.ts`:
  - GET  /api/health -> status do servidor, total de notícias e modelo configurado
  - POST /api/ask    -> { question: string, top_k?: number }
       200:      AskResponse  (status: answered | insufficient | no_results)
       4xx/5xx:  ApiErrorBody (code: INVALID_QUESTION | SEARCH_FAILED | LLM_UNAVAILABLE | INTERNAL)

Não exige frameworks web externos (usa `http.server.ThreadingHTTPServer` da biblioteca padrão).
Execução local:
  export GEMINI_API_KEY="sua-chave-aqui"   # ou crie backend/.env
  python3 backend/server.py                # sobe em http://localhost:3000
"""

from __future__ import annotations

import json
import mimetypes
import os
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
DIST_DIR = PROJECT_ROOT / "dist"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def carregar_arquivo_env(caminho: Path) -> None:
    """Carrega variáveis de um arquivo .env local sem sobrescrever variáveis já definidas."""
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.strip()
        valor = valor.strip().strip('"').strip("'")
        if chave and chave not in os.environ:
            os.environ[chave] = valor


# Carrega backend/.env (se existir) antes de importar gerador_rag
carregar_arquivo_env(BACKEND_DIR / ".env")
carregar_arquivo_env(PROJECT_ROOT / ".env")

import gerador_rag  # noqa: E402
from recuperador import RecuperadorNoticias  # noqa: E402

METODO_BUSCA_PADRAO = os.getenv("RETRIEVAL_METHOD", "tfidf_hibrido")
VERSAO_PROMPT_PADRAO = os.getenv("PROMPT_VERSION", "v4")
CORS_ALLOW_ORIGIN = os.getenv("CORS_ALLOW_ORIGIN", "*")

# Inicializa o índice da Pessoa 1 uma única vez na subida do servidor
RECUPERADOR = RecuperadorNoticias(caminho_csv=str(BACKEND_DIR / "base.csv"))


def separar_titulo_e_trecho(titulo: str, texto_completo: str) -> Tuple[str, Optional[str], str]:
    """
    Evita repetir o título dentro do `excerpt` no `SourceCard.tsx`.
    Na base do scrape-journal, `texto_bruto` contém 'Título. Subtítulo'.
    """
    texto = texto_completo.strip()
    partes = texto.split(". ", 1)
    if len(partes) == 2 and partes[1].strip():
        return titulo, None, partes[1].strip()
    return titulo, None, texto


def converter_para_contrato_front(
    resultado_rag: Dict[str, Any],
    metodo_busca: str,
    elapsed_ms: int,
) -> Tuple[int, Dict[str, Any]]:
    """
    Converte o retorno interno de `gerador_rag.gerar_resposta_rag` para o contrato
    exato de `src/api/types.ts` (AskResponse ou ApiErrorBody).
    """
    status_interno = resultado_rag.get("status")

    if status_interno == "pergunta_vazia":
        return HTTPStatus.BAD_REQUEST, {
            "error": {
                "code": "INVALID_QUESTION",
                "message": "Informe uma pergunta para consultar o acervo.",
            }
        }

    citadas_set = set(resultado_rag.get("fontes_citadas") or [])
    noticias_recuperadas = resultado_rag.get("noticias_recuperadas") or []

    sources: List[Dict[str, Any]] = []
    if status_interno != "sem_noticias_relevantes":
        for n in noticias_recuperadas:
            titulo, subtitulo, excerpt = separar_titulo_e_trecho(
                str(n.get("titulo", "")),
                str(n.get("texto", "")),
            )
            data_pub = n.get("data_publicacao")
            data_iso = str(data_pub)[:10] if data_pub else None
            ref = str(n.get("identificador_rag", ""))
            sources.append({
                "ref": ref,
                "news_id": str(n.get("id", "")),
                "title": titulo,
                "subtitle": subtitulo,
                "excerpt": excerpt,
                "category": str(n.get("categoria", "sem categoria")),
                "url": n.get("link") or None,
                "published_at": data_iso,
                "score": round(float(n.get("similaridade", 0.0)), 4),
                "cited": ref in citadas_set,
            })

    meta = {
        "model": resultado_rag.get("modelo", gerador_rag.MODELO_PADRAO),
        "retrieval_method": metodo_busca, "elapsed_ms": elapsed_ms,
        "prompt_version": resultado_rag.get("versao_prompt", VERSAO_PROMPT_PADRAO),
        "usage": resultado_rag.get("usage"),
    }
    if status_interno in ("erro_configuracao", "erro_api", "resposta_invalida"):
        return HTTPStatus.SERVICE_UNAVAILABLE, {
            "error": {"code": "INVALID_RESPONSE" if status_interno == "resposta_invalida" else "LLM_UNAVAILABLE",
                      "message": resultado_rag["resposta"]},
            "sources": sources, "meta": meta,
        }

    if status_interno == "sem_noticias_relevantes" or not sources:
        status_front = "no_results"
        sources = []
    elif status_interno == "insuficiente" or len(citadas_set) == 0:
        # Recuperou notícias, mas o LLM não citou nenhuma por não sustentarem a resposta
        status_front = "insufficient"
    else:
        status_front = "answered"

    return HTTPStatus.OK, {
        "status": status_front,
        "answer": str(resultado_rag.get("resposta", "")),
        "sources": sources,
        "meta": meta,
    }


def processar_ask(payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """Executa o pipeline completo Pessoa 1 -> Pessoa 2 a partir do payload JSON de /api/ask."""
    inicio = time.perf_counter()

    pergunta = payload.get("question")
    if not isinstance(pergunta, str) or not pergunta.strip() or len(pergunta.strip()) > 500:
        return HTTPStatus.BAD_REQUEST, {
            "error": {
                "code": "INVALID_QUESTION",
                "message": "O campo 'question' deve conter entre 1 e 500 caracteres.",
            }
        }

    top_k_raw = payload.get("top_k", 5)
    if isinstance(top_k_raw, bool) or not isinstance(top_k_raw, int) or not 1 <= top_k_raw <= 10:
        return HTTPStatus.BAD_REQUEST, {"error": {
            "code": "INVALID_QUESTION", "message": "top_k deve ser um inteiro entre 1 e 10."}}
    top_k = top_k_raw

    # Etapa 1 — Pessoa 1 (Recuperação de notícias)
    try:
        noticias = RECUPERADOR.buscar_noticias(
            pergunta=pergunta,
            k=top_k,
            metodo=METODO_BUSCA_PADRAO,
        )
    except Exception:
        return HTTPStatus.INTERNAL_SERVER_ERROR, {
            "error": {
                "code": "SEARCH_FAILED",
                "message": "Não foi possível consultar o acervo. Tente novamente.",
            }
        }

    # Etapa 2 — Pessoa 2 (LLM + Prompt RAG)
    resultado_rag = gerador_rag.gerar_resposta_rag(
        pergunta=pergunta,
        noticias=noticias,
        versao_prompt=VERSAO_PROMPT_PADRAO,
    )
    elapsed_ms = int((time.perf_counter() - inicio) * 1000)
    return converter_para_contrato_front(resultado_rag, METODO_BUSCA_PADRAO, elapsed_ms)


class RagRequestHandler(BaseHTTPRequestHandler):
    """Handler HTTP para a API RAG e (opcionalmente) assets buildados em `dist/`."""

    def _enviar_headers_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", CORS_ALLOW_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _enviar_json(self, status_code: int, body: Dict[str, Any]) -> None:
        dados = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self._enviar_headers_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self._enviar_headers_cors()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        caminho = urlparse(self.path).path

        if caminho == "/api/health":
            resumo = RECUPERADOR.resumo_base()
            self._enviar_json(HTTPStatus.OK, {
                "status": "ok",
                "total_noticias": resumo["total_noticias"],
                "periodo_inicio": resumo["periodo_inicio"][:10],
                "periodo_fim": resumo["periodo_fim"][:10],
                "retrieval_method": METODO_BUSCA_PADRAO,
                "model": gerador_rag.MODELO_PADRAO,
                "prompt_version": VERSAO_PROMPT_PADRAO,
                "api_key_configurada": bool(os.getenv("GEMINI_API_KEY")) and os.getenv("GEMINI_API_KEY") != "coloque_sua_chave_aqui",
            })
            return

        # Se `dist/` existir (ex: deploy unificado em produção), serve o front-end estático
        if DIST_DIR.exists() and not caminho.startswith("/api/"):
            relativo = caminho.lstrip("/") or "index.html"
            alvo = (DIST_DIR / relativo).resolve()
            if not alvo.is_relative_to(DIST_DIR.resolve()) or not alvo.is_file():
                alvo = DIST_DIR / "index.html"
            if alvo.is_file():
                conteudo = alvo.read_bytes()
                tipo_mime, _ = mimetypes.guess_type(str(alvo))
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", tipo_mime or "application/octet-stream")
                self.send_header("Content-Length", str(len(conteudo)))
                self.end_headers()
                self.wfile.write(conteudo)
                return

        self._enviar_json(HTTPStatus.NOT_FOUND, {
            "error": {
                "code": "INTERNAL",
                "message": f"Rota não encontrada: {caminho}",
            }
        })

    def do_POST(self) -> None:  # noqa: N802
        caminho = urlparse(self.path).path
        if caminho != "/api/ask":
            self._enviar_json(HTTPStatus.NOT_FOUND, {
                "error": {
                    "code": "INTERNAL",
                    "message": f"Rota não encontrada: {caminho}",
                }
            })
            return

        try:
            tamanho = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            tamanho = 0

        if tamanho <= 0 or tamanho > 100_000:
            self._enviar_json(HTTPStatus.BAD_REQUEST, {
                "error": {
                    "code": "INVALID_QUESTION",
                    "message": "Corpo da requisição vazio ou inválido.",
                }
            })
            return

        try:
            bruto = self.rfile.read(tamanho).decode("utf-8")
            payload = json.loads(bruto)
            if not isinstance(payload, dict):
                raise ValueError("Payload JSON deve ser um objeto.")
        except Exception:
            self._enviar_json(HTTPStatus.BAD_REQUEST, {
                "error": {
                    "code": "INVALID_QUESTION",
                    "message": "JSON inválido na requisição.",
                }
            })
            return

        try:
            status_code, resposta = processar_ask(payload)
            self._enviar_json(status_code, resposta)
        except Exception:
            self._enviar_json(HTTPStatus.INTERNAL_SERVER_ERROR, {
                "error": {
                    "code": "INTERNAL",
                    "message": "Não foi possível processar a pergunta. Tente novamente.",
                }
            })

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        print(f"[API] {self.address_string()} - {format % args}")


def main() -> None:
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "3000"))
    servidor = ThreadingHTTPServer((host, port), RagRequestHandler)
    chave_ok = "SIM" if os.getenv("GEMINI_API_KEY") else "NÃO (configure GEMINI_API_KEY)"
    print(f"Servidor RAG scrape-journal rodando em http://{host}:{port}")
    print(f"  - Base carregada: {len(RECUPERADOR.df)} notícias ({METODO_BUSCA_PADRAO})")
    print(f"  - Modelo LLM:     {gerador_rag.MODELO_PADRAO} (prompt {VERSAO_PROMPT_PADRAO})")
    print(f"  - API Key pronta: {chave_ok}")
    print("  - Endpoints:      GET /api/health | POST /api/ask")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
        servidor.server_close()


if __name__ == "__main__":
    main()
