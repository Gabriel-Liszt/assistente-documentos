"""Provedores falsos, determinísticos e offline — usados nos testes e para rodar sem chave de API."""

import hashlib
import re
import unicodedata

import numpy as np

from app.provedores.base import ProvedorEmbeddings, ProvedorLLM

_PALAVRA = re.compile(r"\w+", re.UNICODE)


def _tokens(texto: str) -> list[str]:
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return [t for t in _PALAVRA.findall(sem_acento) if len(t) > 2]


class EmbeddingsFalsos(ProvedorEmbeddings):
    """Saco de palavras com hashing: textos com palavras em comum ficam próximos.

    Não entende sinônimos, mas é suficiente para testar a busca de ponta a ponta.
    """

    def __init__(self, dimensao: int = 256):
        self.dimensao = dimensao

    def _indice(self, token: str) -> int:
        resumo = hashlib.md5(token.encode("utf-8")).digest()
        return int.from_bytes(resumo[:4], "little") % self.dimensao

    def _gerar(self, textos: list[str]) -> np.ndarray:
        vetores = np.zeros((len(textos), self.dimensao), dtype=np.float32)
        for i, texto in enumerate(textos):
            for token in _tokens(texto):
                vetores[i, self._indice(token)] += 1.0
        return vetores


class LLMFalso(ProvedorLLM):
    """Não gera texto de verdade: devolve uma resposta fixa e guarda o que recebeu.

    Guardar as chamadas permite aos testes verificar exatamente o que chegaria ao modelo
    (por exemplo, que nenhum trecho de outro perfil foi parar no prompt).
    """

    def __init__(self, resposta: str = "Resposta simulada com base nos trechos fornecidos."):
        self.resposta = resposta
        self.chamadas: list[tuple[str, str]] = []

    def responder(self, sistema: str, mensagem: str) -> str:
        self.chamadas.append((sistema, mensagem))
        return self.resposta
