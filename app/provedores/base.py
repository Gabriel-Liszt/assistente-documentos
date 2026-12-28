"""Interfaces dos provedores de embeddings e de modelo de linguagem."""

from abc import ABC, abstractmethod

import numpy as np


class ProvedorEmbeddings(ABC):
    """Transforma textos em vetores. Os vetores devolvidos são normalizados (norma 1)."""

    dimensao: int

    @abstractmethod
    def _gerar(self, textos: list[str]) -> np.ndarray: ...

    def gerar(self, textos: list[str]) -> np.ndarray:
        if not textos:
            return np.zeros((0, self.dimensao), dtype=np.float32)
        vetores = np.asarray(self._gerar(textos), dtype=np.float32)
        return normalizar(vetores)


class ErroRespostaLLM(RuntimeError):
    """O modelo respondeu, mas a resposta não pode ser usada (vazia, cortada ou recusada)."""


class ProvedorLLM(ABC):
    """Gera uma resposta a partir de uma instrução de sistema e uma mensagem do usuário."""

    @abstractmethod
    def responder(self, sistema: str, mensagem: str) -> str: ...


def normalizar(vetores: np.ndarray) -> np.ndarray:
    normas = np.linalg.norm(vetores, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    return (vetores / normas).astype(np.float32)
