"""Índice vetorial FAISS com busca restrita a um conjunto de IDs."""

from pathlib import Path

import faiss
import numpy as np


class IndiceVetorial:
    """Similaridade de cosseno (produto interno sobre vetores normalizados), busca exata."""

    def __init__(self, dimensao: int):
        self.dimensao = dimensao
        self._indice = faiss.IndexIDMap2(faiss.IndexFlatIP(dimensao))

    @property
    def tamanho(self) -> int:
        return self._indice.ntotal

    def adicionar(self, ids: list[int], vetores: np.ndarray) -> None:
        if len(ids) != len(vetores):
            raise ValueError("quantidade de IDs e de vetores não bate")
        if len(ids) == 0:
            return
        if vetores.shape[1] != self.dimensao:
            raise ValueError(f"dimensão esperada {self.dimensao}, recebida {vetores.shape[1]}")
        self._indice.add_with_ids(
            np.ascontiguousarray(vetores, dtype=np.float32), np.asarray(ids, dtype=np.int64)
        )

    def buscar(
        self, vetor: np.ndarray, k: int, ids_permitidos: list[int]
    ) -> list[tuple[int, float]]:
        """Devolve até k pares (id, pontuação), considerando SOMENTE os IDs permitidos.

        O filtro é aplicado dentro do FAISS, então o top-k já vem só com trechos permitidos.
        """
        if k <= 0 or not ids_permitidos or self.tamanho == 0:
            return []
        seletor = faiss.IDSelectorBatch(np.asarray(ids_permitidos, dtype=np.int64))
        parametros = faiss.SearchParameters(sel=seletor)
        consulta = np.ascontiguousarray(vetor.reshape(1, -1), dtype=np.float32)
        pontuacoes, ids = self._indice.search(consulta, k, params=parametros)
        permitidos = set(ids_permitidos)  # defesa extra: nunca devolver ID fora da lista
        return [
            (int(i), float(p))
            for i, p in zip(ids[0], pontuacoes[0])
            if i != -1 and int(i) in permitidos
        ]

    def salvar(self, caminho: str | Path) -> None:
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._indice, str(caminho))

    @classmethod
    def carregar(cls, caminho: str | Path) -> "IndiceVetorial":
        indice = faiss.read_index(str(caminho))
        novo = cls.__new__(cls)
        novo.dimensao = indice.d
        novo._indice = indice
        return novo
