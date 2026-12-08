"""Testes de contrato e falhas; nenhuma chamada paga ou credencial real."""
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
import gerador_rag as rag
import server
from recuperador import carregar_e_preparar_base

NEWS=[{'id':1475,'identificador_rag':'N1','titulo':'Contrato de Ancelotti',
       'texto':'Ancelotti tem contrato até a Copa do Mundo de 2030.','similaridade':0.3,
       'categoria':'esporte','link':'https://ge.globo.com/noticia','data_publicacao':'2026-10-01'}]

class PipelineTests(unittest.TestCase):
    def test_refusal_with_citations_is_insufficient(self):
        output={'status':'insufficient','answer':'O texto menciona 2030, mas não o vencedor [N1].','cited_refs':['N1']}
        with patch.object(rag,'_chamar_gemini_api',return_value={'output':output,'usage':{'total_token_count':40}}):
            result=rag.gerar_resposta_rag('Quem venceu em 2030?',NEWS,api_key='test')
        status,body=server.converter_para_contrato_front(result,'tfidf_hibrido',10)
        self.assertEqual(status,200);self.assertEqual(body['status'],'insufficient')
        self.assertTrue(body['sources'][0]['cited'])
        self.assertEqual(body['meta']['usage']['total_token_count'],40)

    def test_answer_with_valid_sources(self):
        out={'status':'answered','answer':'Até 2030 [N1].','cited_refs':['N1']}
        self.assertEqual(rag.validar_resposta(out,NEWS),out)

    def test_grouped_citations_are_normalized_and_checked(self):
        news=NEWS+[NEWS[0]|{'id':2,'identificador_rag':'N2'}]
        data={'status':'answered','answer':'Fato [N1, N2].','cited_refs':['N1','N2']}
        self.assertEqual(rag.validar_resposta(data,news)['answer'],'Fato [N1][N2].')
        data['answer']='Fato [N1, N99].';data['cited_refs']=['N1','N99']
        with self.assertRaises(rag.RespostaInvalida):rag.validar_resposta(data,news)

    def test_invalid_or_missing_references_rejected(self):
        for out in [
            {'status':'answered','answer':'Até 2030 [N99].','cited_refs':['N99']},
            {'status':'answered','answer':'Até 2030.','cited_refs':[]},
            {'status':'answered','answer':'Até 2030 [N1].','cited_refs':[]},
            {'status':'answered','answer':'','cited_refs':[]},
            {'status':'unknown','answer':'Até 2030 [N1].','cited_refs':['N1']},
            None,
        ]:
            with self.subTest(out=out),self.assertRaises(rag.RespostaInvalida):rag.validar_resposta(out,NEWS)

    def test_invalid_response_keeps_sources(self):
        with patch.object(rag,'_chamar_gemini_api',return_value={'output':{'status':'answered','answer':'Fato [N99].','cited_refs':['N99']}}):
            result=rag.gerar_resposta_rag('Contrato?',NEWS,api_key='test')
        status,body=server.converter_para_contrato_front(result,'tfidf_hibrido',0)
        self.assertEqual(status,503);self.assertEqual(body['error']['code'],'INVALID_RESPONSE')
        self.assertEqual(len(body['sources']),1)

    def test_no_results_does_not_call_llm(self):
        with patch.object(rag,'_chamar_gemini_api') as call:
            result=rag.gerar_resposta_rag('Nada?',NEWS[:0],api_key='test')
        call.assert_not_called();self.assertEqual(result['status'],'sem_noticias_relevantes')

    def test_each_source_must_meet_threshold(self):
        low=NEWS[0]|{'id':2,'identificador_rag':'N2','similaridade':0.01}
        with patch.object(rag,'_chamar_gemini_api',return_value={'output':{'status':'answered','answer':'2030 [N1].','cited_refs':['N1']}}) as call:
            result=rag.gerar_resposta_rag('Contrato?',NEWS+[low],api_key='test')
        self.assertEqual(len(result['noticias_recuperadas']),1)
        self.assertNotIn('[N2]',call.call_args.args[1])

    def test_timeout_and_quota_keep_sources_without_secrets(self):
        for error in [rag.requests.exceptions.Timeout('SECRET'),SimpleApiError('SECRET',429),RuntimeError('SECRET')]:
            with self.subTest(error=error),patch.object(rag,'_chamar_gemini_api',side_effect=error):
                result=rag.gerar_resposta_rag('Contrato?',NEWS,api_key='test')
                status,body=server.converter_para_contrato_front(result,'tfidf_hibrido',30)
                self.assertEqual(status,503);self.assertEqual(len(body['sources']),1)
                self.assertNotIn('SECRET',json.dumps(body))

    def test_billing_restriction_does_not_promise_temporary_retry(self):
        with patch.object(rag, '_chamar_gemini_api', side_effect=SimpleApiError('SECRET', 402)):
            result = rag.gerar_resposta_rag('Contrato?', NEWS, api_key='test')
        self.assertEqual(result['status'], 'erro_api')
        self.assertIn('saldo', result['resposta'])
        self.assertNotIn('alguns segundos', result['resposta'])
        self.assertEqual(len(result['noticias_recuperadas']), 1)

    def test_missing_key_keeps_sources(self):
        with patch.dict('os.environ',{'GEMINI_API_KEY':''}):
            result=rag.gerar_resposta_rag('Contrato?',NEWS)
        self.assertEqual(result['status'],'erro_configuracao')
        self.assertEqual(len(result['noticias_recuperadas']),1)

    def test_sdk_timeout_and_structured_output(self):
        client=MagicMock();client.__enter__.return_value=client
        client.models.generate_content.return_value=SimpleNamespace(text='{"status":"insufficient","answer":"Não consta.","cited_refs":[]}',usage_metadata=None)
        with patch.object(rag,'TEM_SDK_GENAI',True),patch.object(rag.genai,'Client',return_value=client) as constructor:
            result=rag._chamar_gemini_api('regras','pergunta','secret')
        self.assertEqual(constructor.call_args.kwargs['http_options'].timeout,30000)
        self.assertEqual(client.models.generate_content.call_args.kwargs['config'].response_mime_type,'application/json')
        self.assertEqual(result['output']['status'],'insufficient')

    def test_rest_timeout_and_key_header(self):
        response=MagicMock();response.json.return_value={'candidates':[{'content':{'parts':[{'text':'{"status":"insufficient","answer":"Não consta.","cited_refs":[]}'}]}}]}
        with patch.object(rag,'TEM_SDK_GENAI',False),patch.object(rag.requests,'post',return_value=response) as post:
            rag._chamar_gemini_api('regras','pergunta','secret')
        self.assertEqual(post.call_args.kwargs['timeout'],30)
        self.assertEqual(post.call_args.kwargs['headers']['x-goog-api-key'],'secret')
        self.assertNotIn('secret',post.call_args.args[0])

    def test_input_validation(self):
        for question in ['',None,42,'x'*501]:
            self.assertEqual(server.processar_ask({'question':question})[0],400)
        for k in [True,0,11,2.5,'5',None]:
            self.assertEqual(server.processar_ask({'question':'Vasco','top_k':k})[0],400)

    def test_retrieval_returns_original_and_stable_ids(self):
        news=server.RECUPERADOR.buscar_noticias('João Hilbert Gucci',k=5)
        self.assertIn(1202,[n['id'] for n in news])
        row=server.RECUPERADOR.df.set_index('id').loc[1202]
        found=next(n for n in news if n['id']==1202)
        self.assertEqual(found['texto'],row['texto_bruto'])
        self.assertTrue(found['link'].startswith('https://'))

    def test_empty_and_unknown_queries(self):
        for q in ['', 'quais notícias da base', 'zzzxxyyqqq']:
            self.assertEqual(server.RECUPERADOR.buscar_noticias(q),[])
        with self.assertRaises(ValueError):server.RECUPERADOR.buscar_noticias('Vasco',metodo='typo')

    def test_cleanup_does_not_replace_original_with_processed_text(self):
        import pandas as pd
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'base.csv'
            pd.DataFrame([{'id':1,'texto_bruto':'Original. Subtítulo','texto_limpo':'original','categories':'["esporte"]'},
                          {'id':1,'texto_bruto':'Duplicata','categories':'["esporte"]'},
                          {'id':2,'texto_bruto':None,'texto_limpo':'processado','categories':'["esporte"]'}]).to_csv(path,index=False)
            data=carregar_e_preparar_base(str(path))
        self.assertEqual(len(data),1);self.assertEqual(data.iloc[0]['texto'],'Original. Subtítulo')

class SimpleApiError(Exception):
    def __init__(self,message,code):super().__init__(message);self.code=code

class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=ThreadingHTTPServer(('127.0.0.1',0),server.RagRequestHandler)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
        cls.url=f'http://127.0.0.1:{cls.http.server_port}'
    @classmethod
    def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join()

    def test_health_and_bad_json(self):
        with urlopen(self.url+'/api/health') as res:
            body=json.load(res)
        self.assertEqual(body['total_noticias'],1368)
        self.assertNotIn('GEMINI_API_KEY',json.dumps(body))
        for data in [b'{',b'[]',b'{}']:
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(self.url+'/api/ask',data=data,headers={'Content-Type':'application/json'}))
            self.assertEqual(error.exception.code,400)

    def test_post_without_key_returns_retrieved_sources(self):
        with patch.dict('os.environ',{'GEMINI_API_KEY':''}):
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(self.url+'/api/ask',data=json.dumps({'question':'João Hilbert Gucci'}).encode(),headers={'Content-Type':'application/json'}))
        body=json.load(error.exception)
        self.assertEqual(error.exception.code,503)
        self.assertGreater(len(body['sources']),0)

if __name__=='__main__':unittest.main()
