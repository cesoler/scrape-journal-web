# -*- coding: utf-8 -*-
"""
Avaliação da Pessoa 4: busca (tfidf_simples × tfidf_hibrido) e geração (RAG completo).

Uso:
    python3 avaliacao/avaliar.py busca                 # só a recuperação (não precisa de chave)
    python3 avaliacao/avaliar.py rag [URL_DA_API]      # RAG completo pelo back-end local
                                                       # (padrão: http://localhost:3000, subir antes com
                                                       #  python3 backend/server.py)

Saídas em avaliacao/:
    resultados_busca.csv   uma linha por pergunta × método (top-5, P@5, Hit@5, RR, score top-1)
    resumo_busca.csv       médias por método e por tipo de pergunta
    respostas_rag.json     respostas brutas da API (para auditoria)
    resultados_rag.csv     uma linha por pergunta, com colunas de avaliação manual a preencher
"""

import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "backend"))

METODOS = ["tfidf_simples", "tfidf_hibrido"]
API_PADRAO = "http://localhost:3000"


def carregar_perguntas():
    with open(os.path.join(AQUI, "perguntas.json"), encoding="utf-8") as f:
        return json.load(f)["perguntas"]


def metricas(ids, relevantes, com_resposta):
    rel = set(relevantes)
    resp = set(com_resposta)
    p5 = sum(1 for i in ids if i in rel) / 5 if rel else None
    hit = (1 if any(i in resp for i in ids) else 0) if resp else None
    rr = None
    if resp:
        rr = 0.0
        for pos, i in enumerate(ids, start=1):
            if i in resp:
                rr = 1 / pos
                break
    return p5, hit, rr


def fmt(v):
    return "" if v is None else f"{v:.3f}"


def avaliar_busca():
    from recuperador import RecuperadorNoticias

    rec = RecuperadorNoticias()
    perguntas = carregar_perguntas()
    linhas = []
    for q in perguntas:
        for metodo in METODOS:
            res = rec.buscar_noticias(q["pergunta"], k=5, metodo=metodo)
            ids = [r["id"] for r in res]
            p5, hit, rr = metricas(ids, q["relevantes"], q["com_resposta"])
            linhas.append({
                "id": q["id"], "tipo": q["tipo"], "categoria": q["categoria"],
                "pergunta": q["pergunta"], "metodo": metodo,
                "top5_ids": " ".join(map(str, ids)),
                "relevantes_no_top5": " ".join(str(i) for i in ids if i in set(q["relevantes"])),
                "p_at_5": fmt(p5), "hit_at_5": "" if hit is None else hit, "rr": fmt(rr),
                "score_top1": f"{res[0]['similaridade']:.4f}" if res else "",
                "top5_titulos": " | ".join(r["titulo"][:70] for r in res),
            })

    with open(os.path.join(AQUI, "resultados_busca.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)

    # Resumo: médias por método (geral e por tipo), ignorando perguntas sem gabarito
    grupos = defaultdict(lambda: defaultdict(list))
    for l in linhas:
        for chave in ("TODAS", l["tipo"]):
            g = grupos[(chave, l["metodo"])]
            for m in ("p_at_5", "hit_at_5", "rr"):
                if l[m] != "":
                    g[m].append(float(l[m]))
            g["score_top1"].append(float(l["score_top1"] or 0))
    resumo = []
    for (tipo, metodo), g in sorted(grupos.items()):
        media = lambda xs: f"{sum(xs) / len(xs):.3f}" if xs else ""
        resumo.append({
            "tipo": tipo, "metodo": metodo, "n_perguntas": len(g["score_top1"]),
            "P@5_medio": media(g["p_at_5"]), "Hit@5": media(g["hit_at_5"]),
            "MRR": media(g["rr"]), "score_top1_medio": media(g["score_top1"]),
        })
    with open(os.path.join(AQUI, "resumo_busca.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(resumo[0].keys()))
        w.writeheader()
        w.writerows(resumo)
    for r in resumo:
        print(r)


def post_json(url, body, tentativas=4):
    dados = json.dumps(body).encode("utf-8")
    for t in range(tentativas):
        req = urllib.request.Request(url, data=dados, headers={"Content-Type": "application/json"})
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read()), time.perf_counter() - inicio
        except urllib.error.HTTPError as e:
            corpo = json.loads(e.read() or b"{}")
            msg = str(corpo.get("error", {}).get("message", ""))
            if e.code == 503 and "limite" in msg.lower() and t < tentativas - 1:
                time.sleep(15 * (t + 1))  # limite por minuto do plano gratuito
                continue
            return e.code, corpo, time.perf_counter() - inicio
    return None, {}, 0.0


def avaliar_rag(base_url):
    perguntas = carregar_perguntas()
    brutas, linhas = [], []
    for q in perguntas:
        status_http, corpo, segundos = post_json(f"{base_url.rstrip('/')}/api/ask", {"question": q["pergunta"], "top_k": 5})
        brutas.append({"id": q["id"], "pergunta": q["pergunta"], "http": status_http, "resposta": corpo})
        fontes = corpo.get("sources", []) if isinstance(corpo, dict) else []
        citadas = [int(s["news_id"]) for s in fontes if s.get("cited")]
        rel = set(q["relevantes"])
        linhas.append({
            "id": q["id"], "tipo": q["tipo"], "pergunta": q["pergunta"],
            "http": status_http, "status": corpo.get("status", corpo.get("error", {}).get("code", "")),
            "recuperadas_ids": " ".join(s["news_id"] for s in fontes),
            "citadas_ids": " ".join(map(str, citadas)),
            "citadas_relevantes": f"{sum(1 for c in citadas if c in rel)}/{len(citadas)}" if citadas else "0/0",
            "tempo_s": f"{segundos:.2f}",
            "resposta": (corpo.get("answer") or corpo.get("error", {}).get("message", "")).replace("\n", " "),
            # Colunas de avaliação manual
            "sustentada (sim/parcial/nao)": "",
            "citacoes_corretas (x/y)": "",
            "conhecimento_externo (sim/nao)": "",
            "reconheceu_falta (sim/nao/na)": "",
            "observacoes": "",
        })
        print(q["id"], status_http, linhas[-1]["status"], linhas[-1]["tempo_s"] + "s")
        time.sleep(4)  # respeita o limite de requisições por minuto
    with open(os.path.join(AQUI, "respostas_rag.json"), "w", encoding="utf-8") as f:
        json.dump(brutas, f, ensure_ascii=False, indent=1)
    with open(os.path.join(AQUI, "resultados_rag.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)


if __name__ == "__main__":
    etapa = sys.argv[1] if len(sys.argv) > 1 else "busca"
    if etapa == "busca":
        avaliar_busca()
    elif etapa == "rag":
        avaliar_rag(sys.argv[2] if len(sys.argv) > 2 else API_PADRAO)
    else:
        sys.exit(__doc__)
