# -*- coding: utf-8 -*-
"""
Módulo de Organização da Base e Recuperação de Notícias (Pessoa 1)
Projeto: scrape-journal — Assistente com RAG (Unidade 4)

Responsabilidades deste módulo:
1. Carregar e auditar a base de notícias do scrape-journal (CSV).
2. Tratar registros vazios e duplicados mantendo a ligação (ID e URL) com a notícia original.
3. Separar título e texto completo disponível (título + subtítulo) preservando o texto original
   para leitura pelo LLM (Pessoa 2) e exibição na interface (Pessoa 3).
4. Implementar a busca e recuperação das Top-K notícias mais relevantes para uma pergunta,
   com uma referência TF-IDF simples e uma combinação híbrida de palavras, lemas e caracteres.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Caminho padrão para a base no repositório
CAMINHO_BASE_PADRAO = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "base.csv"
)

# Stopwords do português + termos meta de perguntas ("quais", "notícias", "base", "falam", etc.)
# Remover essas palavras da consulta evita que perguntas como "Quais notícias da base falam sobre X?"
# dêem peso indevido às palavras "notícias" ou "base" em vez do tema X.
STOPWORDS_E_META_PERGUNTA = {
    # Stopwords comuns do português
    "a", "à", "ao", "aos", "aquela", "aquelas", "aquele", "aqueles", "aquilo",
    "as", "às", "até", "com", "como", "da", "das", "de", "dela", "delas", "dele",
    "deles", "depois", "do", "dos", "e", "é", "ela", "elas", "ele", "eles", "em",
    "entre", "era", "eram", "essa", "essas", "esse", "esses", "esta", "está",
    "estão", "estas", "este", "estes", "eu", "foi", "foram", "há", "isso", "isto",
    "já", "lhe", "lhes", "mais", "mas", "me", "mesmo", "meu", "meus", "minha",
    "minhas", "muito", "na", "nas", "nem", "no", "nos", "nós", "nossa", "nossas",
    "nosso", "nossos", "num", "numa", "o", "os", "ou", "para", "pela", "pelas",
    "pelo", "pelos", "por", "qual", "quais", "quando", "que", "quem", "são", "se",
    "sem", "ser", "seu", "seus", "só", "sua", "suas", "também", "te", "tem", "têm",
    "tinha", "um", "uma", "umas", "uns", "você", "vocês",
    # Palavras típicas de perguntas ao assistente RAG que não representam o tema da notícia
    "noticia", "noticias", "notícia", "notícias", "base", "acervo", "fala", "falam",
    "informa", "informam", "diz", "dizem", "conta", "contam", "mostra", "mostram",
    "existe", "existem", "temos", "sobre", "acerca", "respeito", "relacionada",
    "relacionadas", "relacionado", "relacionados", "traz", "trazem", "aborda", "abordam"
}

# Dicionário leve de expansão semântica para termos gerais muito comuns em consultas
# (Ajuda métodos lexicais como TF-IDF a conectarem hiperônimos aos termos jornalísticos do corpus)
EXPANSAO_CONSULTA = {
    "economica": "economia tributária imposto fiscal inflação juros",
    "economicas": "economia tributária imposto fiscal inflação juros",
    "economico": "economia tributária imposto fiscal inflação juros",
    "economicos": "economia tributária imposto fiscal inflação juros",
    "economia": "tributária imposto fiscal inflação juros",
    "contratacoes": "contratação contratar reforços janela transferências",
    "contratacao": "contratar contratações reforços janela transferências",
}


def expandir_termos_consulta(consulta_limpa: str) -> str:
    """Adiciona termos semanticamente associados caso alguma palavra-chave apareça na consulta."""
    import unicodedata
    tokens = consulta_limpa.split()
    extras = []
    for token in tokens:
        token_sem_acento = "".join(
            c for c in unicodedata.normalize("NFD", token)
            if unicodedata.category(c) != "Mn"
        )
        if token_sem_acento in EXPANSAO_CONSULTA:
            extras.append(EXPANSAO_CONSULTA[token_sem_acento])
    if extras:
        return consulta_limpa + " " + " ".join(extras)
    return consulta_limpa


def formatar_categoria(valor: Any) -> str:
    """Converte o campo `categories` (ex: '["esporte"]') em texto limpo ('esporte')."""
    if isinstance(valor, str):
        valor_strip = valor.strip()
        if valor_strip.startswith("["):
            try:
                lista = json.loads(valor_strip)
                if isinstance(lista, list) and lista:
                    return ", ".join(str(item).strip() for item in lista)
            except json.JSONDecodeError:
                pass
        return valor_strip if valor_strip else "sem categoria"

    if isinstance(valor, list):
        return ", ".join(str(item).strip() for item in valor) if valor else "sem categoria"

    return "sem categoria"


def extrair_titulo_e_texto(texto_bruto: str) -> Tuple[str, str]:
    """
    Separa o título (primeira sentença) do texto completo disponível (título + subtítulo).
    Preserva o texto original completo para envio ao LLM.
    """
    texto = str(texto_bruto).strip()
    # Na base do scrape-journal, título e subtítulo são separados pelo primeiro '. '
    partes = texto.split(". ", 1)
    titulo = partes[0].strip()
    if titulo and not titulo.endswith((".", "!", "?")):
        titulo_limpo = titulo
    else:
        titulo_limpo = titulo.rstrip(".")
    return titulo_limpo, texto


def extrair_editoria_url(url: str) -> str:
    """
    Extrai palavras-chave de editoria presentes na URL (ex: '/economia/', '/futebol/selecao-brasileira/',
    '/eleicoes/', '/pop-arte/') para enriquecer o índice de busca sem alterar o texto original.
    """
    if not url:
        return ""
    caminho = urlparse(str(url)).path
    ignorar = {
        "noticia", "post-coluna", "blogs", "coluna", "playlist", "video",
        "index", "ultimas-noticias", "sp", "rj", "mg", "sc", "rs", "pr", "ba", "pe", "ce", "df"
    }
    partes = [
        p.replace("-", " ")
        for p in caminho.split("/")
        if p and not p.isdigit() and p not in ignorar and not p.endswith(".ghtml")
    ]
    # Pegamos apenas os diretórios de editoria (excluindo o slug final que já é o título)
    editorias = partes[:-1] if len(partes) > 1 else partes
    return " ".join(editorias)


def limpar_texto_para_busca(texto: str) -> str:
    """
    Normaliza um texto (pergunta ou documento) para a busca lexical:
    - converte para minúsculas;
    - preserva letras acentuadas e números;
    - remove stopwords e palavras-meta de pergunta ('quais notícias da base falam sobre...').
    """
    tokens = re.findall(r"[a-zà-ÿ0-9]+", str(texto).lower())
    tokens_filtrados = [
        t for t in tokens
        if t not in STOPWORDS_E_META_PERGUNTA and len(t) > 1
    ]
    return " ".join(tokens_filtrados)


def carregar_e_preparar_base(caminho_csv: str = CAMINHO_BASE_PADRAO) -> pd.DataFrame:
    """
    Carrega o CSV da base do scrape-journal, verifica as colunas obrigatórias,
    remove registros vazios ou duplicados sem perder o vínculo com o `id` e `canonical_url`
    originais, e prepara as colunas para busca e envio ao LLM.
    """
    if not os.path.exists(caminho_csv):
        raise FileNotFoundError(
            f"Arquivo da base não encontrado em: {caminho_csv}"
        )

    df = pd.read_csv(caminho_csv)

    colunas_obrigatorias = {"id", "texto_bruto", "categories"}
    faltantes = colunas_obrigatorias - set(df.columns)
    if faltantes:
        raise ValueError(
            f"O CSV não possui as colunas obrigatórias: {sorted(faltantes)}"
        )

    # 1. Preservar texto original (texto_bruto) e tratar registros vazios
    df["texto_original"] = (
        df["texto_bruto"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Não usar texto pré-processado como se fosse o original.
    df = df[(df["texto_original"] != "") & df["id"].notna()].copy()

    # 2. Tratar duplicados preservando o primeiro registro e seu ID original
    df = df.drop_duplicates(subset=["id"], keep="first")
    if "canonical_url" in df.columns:
        # Remove duplicatas de URL apenas quando a URL não estiver vazia
        com_url = df["canonical_url"].notna() & (df["canonical_url"].astype(str).str.strip() != "")
        df_com_url = df[com_url].drop_duplicates(subset=["canonical_url"], keep="first")
        df_sem_url = df[~com_url]
        df = pd.concat([df_com_url, df_sem_url], ignore_index=True)

    df = df.drop_duplicates(subset=["texto_original"], keep="first").sort_values("id").reset_index(drop=True)

    # 3. Extrair campos padronizados para a Pessoa 2 (LLM) e Pessoa 3 (Interface)
    titulos_e_textos = df["texto_original"].apply(extrair_titulo_e_texto)
    df["titulo"] = [t[0] for t in titulos_e_textos]
    df["texto"] = [t[1] for t in titulos_e_textos]
    df["categoria"] = df["categories"].apply(formatar_categoria)
    df["link"] = (
        df["canonical_url"].fillna("").astype(str).str.strip()
        if "canonical_url" in df.columns
        else ""
    )
    df["data_publicacao"] = (
        df["published_at"].fillna("").astype(str).str.strip()
        if "published_at" in df.columns
        else ""
    )

    # 4. Criar coluna de busca combinando texto limpo + editoria da URL + categoria + lemas
    df["editoria_url"] = df["link"].apply(extrair_editoria_url)
    texto_limpo_col = df["texto_limpo"].fillna(df["texto_original"]) if "texto_limpo" in df.columns else df["texto_original"]
    texto_enriquecido = (
        texto_limpo_col.astype(str)
        + " "
        + df["editoria_url"].astype(str)
        + " "
        + df["categoria"].astype(str)
    )
    df["texto_busca"] = texto_enriquecido.apply(limpar_texto_para_busca)

    if "texto_processado" in df.columns:
        lemas_enriquecidos = (
            df["texto_processado"].fillna("").astype(str)
            + " "
            + df["editoria_url"].astype(str)
        )
        df["lemas_busca"] = lemas_enriquecidos.apply(limpar_texto_para_busca)
    else:
        df["lemas_busca"] = df["texto_busca"]

    return df


class RecuperadorNoticias:
    """
    Motor de recuperação de notícias para o sistema RAG (Unidade 4).

    Estratégias suportadas:
    - "tfidf_hibrido" (Padrão recomendado): combina TF-IDF de palavras/bigramas do texto limpo,
      TF-IDF dos lemas e TF-IDF de n-gramas de caracteres (char_wb 4-5) para capturar tanto
      termos exatos quanto radicais morfológicos (ex: 'contratações' <-> 'contratar'/'contrato',
      'econômicas' <-> 'economia').
    - "tfidf_simples": reaproveita diretamente o TF-IDF de tokens sem stopwords da Unidade 3.
    """

    def __init__(self, caminho_csv: str = CAMINHO_BASE_PADRAO):
        self.caminho_csv = caminho_csv
        self.df = carregar_e_preparar_base(caminho_csv)

        # Referência simples: TF-IDF unigramas dos lemas exportados da Unidade 3,
        # sem editoria, categoria, expansão ou n-gramas de caracteres.
        self.vec_simples = TfidfVectorizer()
        texto_referencia = self.df["texto_processado"].fillna("") if "texto_processado" in self.df else self.df["texto_original"]
        self.mat_simples = self.vec_simples.fit_transform(texto_referencia)

        # Vetorizador 1: Palavras e bigramas no texto limpo sem stopwords/meta-termos
        self.vec_palavras = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True
        )
        self.mat_palavras = self.vec_palavras.fit_transform(self.df["texto_busca"])

        # Vetorizador 2: Palavras nos lemas (Unidade 3)
        self.vec_lemas = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True
        )
        self.mat_lemas = self.vec_lemas.fit_transform(self.df["lemas_busca"])

        # Vetorizador 3: N-gramas de caracteres dentro das fronteiras de palavra (captura radicais)
        self.vec_char = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(4, 5),
            min_df=2,
            sublinear_tf=True
        )
        self.mat_char = self.vec_char.fit_transform(self.df["texto_busca"])

    def buscar_noticias(
        self,
        pergunta: str,
        k: int = 5,
        metodo: str = "tfidf_hibrido",
        similaridade_minima: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Recebe uma pergunta em linguagem natural e devolve as `k` notícias mais relacionadas.

        Retorna uma lista de dicionários no formato combinado para integração com Pessoa 2 e Pessoa 3:
        [
            {
                "id": int,
                "identificador_rag": "N1", # N1..Nk para citação direta no prompt da Pessoa 2
                "titulo": str,
                "texto": str,              # Texto original completo preservado para o LLM
                "categoria": str,
                "link": str,
                "data_publicacao": str,
                "similaridade": float
            },
            ...
        ]
        """
        if metodo not in ("tfidf_simples", "tfidf_hibrido"):
            raise ValueError("Método de recuperação desconhecido.")
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 10:
            raise ValueError("k deve ser um inteiro entre 1 e 10.")
        if not pergunta or not str(pergunta).strip():
            return []

        consulta_limpa = limpar_texto_para_busca(pergunta)
        if not consulta_limpa:
            return []

        if metodo == "tfidf_simples":
            v_pal = self.vec_simples.transform([consulta_limpa])
            similaridades = cosine_similarity(v_pal, self.mat_simples)[0]
        else:
            # Método padrão: TF-IDF Híbrido (50% palavras + 25% lemas + 25% radicais char_wb)
            consulta_expandida = expandir_termos_consulta(consulta_limpa)
            v_pal = self.vec_palavras.transform([consulta_expandida])
            v_lem = self.vec_lemas.transform([consulta_expandida])
            v_chr = self.vec_char.transform([consulta_limpa])

            sim_pal = cosine_similarity(v_pal, self.mat_palavras)[0]
            sim_lem = cosine_similarity(v_lem, self.mat_lemas)[0]
            sim_chr = cosine_similarity(v_chr, self.mat_char)[0]

            similaridades = (0.50 * sim_pal) + (0.25 * sim_lem) + (0.25 * sim_chr)

        k_efetivo = min(k, len(self.df))
        indices_ordenados = np.argsort(similaridades)[::-1][:k_efetivo]

        resultados: List[Dict[str, Any]] = []
        for posicao, idx in enumerate(indices_ordenados, start=1):
            score = float(similaridades[idx])
            if score <= 0 or score < similaridade_minima:
                continue

            linha = self.df.iloc[idx]
            resultados.append({
                "id": int(linha["id"]),
                "identificador_rag": f"N{posicao}",
                "titulo": str(linha["titulo"]),
                "texto": str(linha["texto"]),
                "categoria": str(linha["categoria"]),
                "link": str(linha["link"]) if linha["link"] else None,
                "data_publicacao": str(linha["data_publicacao"]) if linha["data_publicacao"] else None,
                "similaridade": round(score, 4)
            })

        return resultados

    def resumo_base(self) -> Dict[str, Any]:
        """Retorna estatísticas rápidas da base carregada para auditoria e documentação."""
        return {
            "total_noticias": int(len(self.df)),
            "categorias": self.df["categoria"].value_counts().to_dict(),
            "periodo_inicio": str(self.df["data_publicacao"].min()),
            "periodo_fim": str(self.df["data_publicacao"].max()),
            "noticias_com_link": int((self.df["link"] != "").sum()),
            "tamanho_medio_texto_caracteres": round(float(self.df["texto"].str.len().mean()), 1)
        }


# Instância global opcional para facilitar importação direta: `from recuperador import buscar_noticias`
_RECUPERADOR_PADRAO: Optional[RecuperadorNoticias] = None


def buscar_noticias(
    pergunta: str,
    k: int = 5,
    caminho_csv: str = CAMINHO_BASE_PADRAO,
    metodo: str = "tfidf_hibrido",
    similaridade_minima: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Função principal de interface da Pessoa 1 para as Pessoas 2, 3 e 4.
    Recebe uma pergunta e retorna as `k` notícias mais relacionadas.
    """
    global _RECUPERADOR_PADRAO
    if _RECUPERADOR_PADRAO is None or _RECUPERADOR_PADRAO.caminho_csv != caminho_csv:
        _RECUPERADOR_PADRAO = RecuperadorNoticias(caminho_csv=caminho_csv)
    return _RECUPERADOR_PADRAO.buscar_noticias(
        pergunta=pergunta,
        k=k,
        metodo=metodo,
        similaridade_minima=similaridade_minima
    )


if __name__ == "__main__":
    rec = RecuperadorNoticias()
    print("=== RESUMO DA BASE SCRAPE-JOURNAL ===")
    print(json.dumps(rec.resumo_base(), indent=2, ensure_ascii=False))

    perguntas_exemplo = [
        "Quais notícias da base falam sobre contratações no futebol?",
        "notícias sobre medidas econômicas do governo",
        "O que a base informa sobre a seleção brasileira?"
    ]

    for pergunta in perguntas_exemplo:
        print("\n" + "=" * 80)
        print(f"PERGUNTA: {pergunta}")
        print("=" * 80)
        noticias = rec.buscar_noticias(pergunta, k=5)
        for n in noticias:
            print(
                f"[{n['identificador_rag']}] ID: {n['id']} | "
                f"Sim: {n['similaridade']:.4f} | Cat: {n['categoria']}"
            )
            print(f"    Título: {n['titulo']}")
            print(f"    Texto:  {n['texto']}")
            print(f"    Link:   {n['link']}")
