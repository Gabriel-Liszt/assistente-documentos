"""Pontuação lexical (BM25) para reforçar a busca vetorial.

Os embeddings captam o sentido, mas são fracos com termos exatos (siglas, nomes, "branch").
O BM25 compensa isso. Ele só recebe trechos que o FAISS já devolveu para o perfil, então nem a
frequência das palavras usa conteúdo de outro perfil.
"""

import math
import re
import unicodedata
from collections import Counter

_PALAVRA = re.compile(r"\w+", re.UNICODE)
_VAZIAS = {
    *("a", "o", "as", "os", "um", "uma", "de", "do", "da", "dos", "das", "em", "no", "na", "nos"),
    *("nas", "por", "para", "com", "que", "e", "ou", "se", "ao", "eu", "meu", "minha", "qual"),
    *("quais", "quem", "como", "quanto", "quantos", "quantas"),
}
_TAMANHO_RADICAL = 5  # "reinicie" e "reinicio" → "reini"
_K1 = 1.2
_B = 0.75
_SATURACAO = 3.0


def termos(texto: str) -> list[str]:
    """Palavras sem acento, sem palavras vazias e reduzidas a um radical simples."""
    decomposto = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return [
        p[:_TAMANHO_RADICAL]
        for p in _PALAVRA.findall(sem_acento)
        if len(p) > 1 and p not in _VAZIAS
    ]


def pontuar(pergunta: str, textos: list[str]) -> list[float]:
    """BM25 de cada texto para a pergunta, comprimido para o intervalo de 0 a 1."""
    documentos = [Counter(termos(t)) for t in textos]
    if not documentos:
        return []
    tamanhos = [sum(d.values()) for d in documentos]
    media = sum(tamanhos) / len(tamanhos) or 1.0
    consulta = set(termos(pergunta))
    total = len(documentos)
    pesos = {}
    for termo in consulta:
        presentes = sum(termo in d for d in documentos)
        pesos[termo] = math.log(1 + (total - presentes + 0.5) / (presentes + 0.5))

    pontuacoes = []
    for documento, tamanho in zip(documentos, tamanhos):
        norma = _K1 * (1 - _B + _B * tamanho / media)
        bm25 = sum(
            pesos[t] * documento[t] * (_K1 + 1) / (documento[t] + norma)
            for t in consulta
            if t in documento
        )
        pontuacoes.append(bm25 / (bm25 + _SATURACAO))
    return pontuacoes
