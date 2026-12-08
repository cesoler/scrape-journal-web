"""Avaliação reproduzível, sem respostas ou julgamentos fabricados.
Execute: .venv/bin/python evaluation/avaliar.py [--llm] [--output evaluation/resultados]
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import platform
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from recuperador import RecuperadorNoticias
import gerador_rag


def salvar_csv(path, rows):
    if rows:
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


def avaliar(output: Path, llm: bool = False, endpoint: str | None = None):
    output.mkdir(parents=True, exist_ok=True)
    base = ROOT / 'backend/base.csv'
    with base.open() as f:
        raw = list(csv.DictReader(f))
    engine = RecuperadorNoticias()
    audit = engine.resumo_base() | {
        'sha256_csv': hashlib.sha256(base.read_bytes()).hexdigest(),
        'linhas_csv': len(raw), 'linhas_descartadas': len(raw) - len(engine.df),
        'campos': list(raw[0]),
        'vazios_por_campo': {k: sum(not r[k].strip() for r in raw) for k in raw[0]},
        'duplicatas': {k: len(raw) - len({r[k] for r in raw}) for k in ['id','canonical_url','texto_bruto']},
        'texto_original_preservado': all(row['texto'] == next(r['texto_bruto'] for r in raw if int(r['id']) == row['id']) for _,row in engine.df.iterrows()),
        'corpo_completo_disponivel': False,
    }
    (output / 'auditoria.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')
    dataset = json.loads((ROOT / 'evaluation/perguntas.json').read_text())
    records, details, generations = [], [], []
    for case in dataset['perguntas']:
        for method in ['tfidf_simples', 'tfidf_hibrido']:
            start = time.perf_counter()
            news = engine.buscar_noticias(case['pergunta'], k=5, metodo=method)
            elapsed = (time.perf_counter()-start)*1000
            ids = [n['id'] for n in news]
            expected = set(case['fontes_esperadas'])
            hits = len(expected.intersection(ids))
            relevant_hits = sum(case['julgamentos_pool'].get(str(i), 0) for i in ids)
            records.append(dict(id=case['id'],tipo=case['tipo'],categoria=case['categoria'],metodo=method,
                ids_recuperados=';'.join(map(str,ids)),ids_esperados=';'.join(map(str,sorted(expected))),
                fontes_esperadas_no_top5=hits,relevantes_top5=relevant_hits,precisao_pool_top5=relevant_hits/5,precisao_referencias_top5=hits/5 if expected else '',
                cobertura_referencias=hits/len(expected) if expected else '',
                sucesso_top5=int(hits>0) if expected else '',tempo_ms=round(elapsed,3),
                melhor_score=news[0]['similaridade'] if news else 0))
            details.append(dict(id=case['id'],metodo=method,pergunta=case['pergunta'],noticias=news))
            if llm and (not endpoint or method == 'tfidf_hibrido'):
                if endpoint:
                    import requests
                    start_api = time.perf_counter()
                    try:
                        response = requests.post(endpoint.rstrip('/') + '/api/ask',
                                                 json={'question':case['pergunta'],'top_k':5},timeout=65)
                        body = response.json()
                        result = {'http_status':response.status_code,'status':body.get('status', 'erro_api'),
                                  'codigo_erro':body.get('error',{}).get('code'),
                                  'resposta':body.get('answer', body.get('error',{}).get('message','')),
                                  'fontes_citadas':[n['ref'] for n in body.get('sources',[]) if n.get('cited')],
                                  'noticias_recuperadas':body.get('sources',[]),
                                  'meta':body.get('meta'), 'tempo_resposta_segundos':round(time.perf_counter()-start_api,3)}
                    except (requests.RequestException,ValueError) as exc:
                        result = {'status':'erro_transporte','erro':type(exc).__name__}
                    # Limita o ritmo de uso da cota gratuita; não repete chamadas automaticamente.
                    time.sleep(5)
                else:
                    result = gerador_rag.gerar_resposta_rag(case['pergunta'], news, versao_prompt='v4')
                generations.append(dict(id=case['id'],metodo=method,pergunta=case['pergunta'],
                    esperado=case['resposta_esperada'],resultado=result,
                    revisao={'fidelidade':None,'citacoes_sustentam_afirmacoes':None,
                             'reconheceu_insuficiencia':None,'utilidade':None,'observacoes':None},
                    custo_estimado=None))
            else:
                generations.append(dict(id=case['id'],metodo=method,status='apenas_recuperacao' if endpoint else 'pendente_chave_e_execucao_real'))
    salvar_csv(output/'recuperacao.csv',records)
    (output/'noticias_recuperadas.json').write_text(json.dumps(details,ensure_ascii=False,indent=2)+'\n')
    (output/'geracao.json').write_text(json.dumps(generations,ensure_ascii=False,indent=2)+'\n')
    summary={}
    for method in ['tfidf_simples','tfidf_hibrido']:
        applicable=[r for r in records if r['metodo']==method and r['tipo']!='sem_resposta']
        summary[method]={
            'perguntas_respondiveis':len(applicable),
            'media_precisao_pool_top5':round(sum(r['precisao_pool_top5'] for r in applicable)/len(applicable),4),
            'media_precisao_referencias_top5':round(sum(r['precisao_referencias_top5'] for r in applicable)/len(applicable),4),
            'media_cobertura_referencias':round(sum(r['cobertura_referencias'] for r in applicable)/len(applicable),4),
            'taxa_sucesso_top5':round(sum(r['sucesso_top5'] for r in applicable)/len(applicable),4),
            'tempo_medio_ms':round(sum(r['tempo_ms'] for r in applicable)/len(applicable),3),
        }
    report={'executado_em':datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(),
            'python':platform.python_version(),'dataset_sha256':hashlib.sha256((ROOT/'evaluation/perguntas.json').read_bytes()).hexdigest(),
            'base_sha256':audit['sha256_csv'],'total_perguntas':len(dataset['perguntas']),
            'tipos':dict(Counter(c['tipo'] for c in dataset['perguntas'])),
            'metodos':summary,'geracao_executada':llm,
            'limitacao':'P@5 usa julgamentos do pool unido dos dois top-5, revisados por assistente, sem ajuste posterior da busca. Referências esperadas são exemplos anotados, não todos os documentos relevantes do corpus. Precisão e cobertura são relativas a essas referências; não equivalem a precisão/recall exaustivos. Perguntas criadas a partir do acervo por assistente; requerem revisão da equipe. Resultados exploratórios, sem significância estatística.',
            'endpoint':endpoint,'modelo':gerador_rag.MODELO_PADRAO,'prompt':'v4','limiar':gerador_rag.LIMIAR_SIMILARIDADE_MINIMA,
            'temperatura':gerador_rag.TEMPERATURA_PADRAO,'max_output_tokens':gerador_rag.MAX_TOKENS_SAIDA,
            'timeout_segundos':gerador_rag.TIMEOUT_SEGUNDOS}
    (output/'resumo.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--llm',action='store_true',help='Executar 40 consultas reais; exige chave Gemini configurada.')
    parser.add_argument('--endpoint',help='URL pública; avalia a geração híbrida no servidor sem copiar a chave para a máquina.')
    parser.add_argument('--output',type=Path,default=ROOT/'evaluation/resultados')
    args=parser.parse_args()
    if args.llm and not args.endpoint:
        import os
        if not os.getenv('GEMINI_API_KEY') or os.getenv('GEMINI_API_KEY')=='coloque_sua_chave_aqui':
            parser.error('Configure GEMINI_API_KEY no backend/.env antes de usar --llm.')
    avaliar(args.output,args.llm,args.endpoint)
