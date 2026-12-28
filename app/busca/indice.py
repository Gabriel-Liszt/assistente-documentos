"""Índice vetorial FAISS com busca restrita a um conjunto de IDs."""

from pathlib import Path

import faiss
import numpy as np


class FiltroIds:
    """Conjunto de IDs permitidos, pronto para o FAISS e reutilizável entre buscas.

    Usa um mapa de bits (1 bit por ID): ocupa pouco e responde em tempo constante.
    """

    def __init__(self, ids: list[int]):
        self.quantidade = len(ids)
        marcados = np.zeros(max(ids, default=0) + 1, dtype=bool)
        marcados[np.asarray(ids, dtype=np.int64)] = True
        self._marcados = marcados
        self._bits = np.packbits(marcados, bitorder="little")
        self.seletor = faiss.IDSelectorBitmap(self._bits)

    def permite(self, id_trecho: int) -> bool:
        return 0 <= id_trecho < len(self._marcados) and bool(self._marcados[id_trecho])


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

    def buscar(self, vetor: np.ndarray, k: int, filtro: FiltroIds) -> list[tuple[int, float]]:
        """Devolve até k pares (id, pontuação), considerando SOMENTE os IDs permitidos.

        O filtro é aplicado dentro do FAISS, então o top-k já vem só com trechos permitidos.
        """
        if k <= 0 or filtro.quantidade == 0 or self.tamanho == 0:
            return []
        parametros = faiss.SearchParameters(sel=filtro.seletor)
        consulta = np.ascontiguousarray(vetor.reshape(1, -1), dtype=np.float32)
        pontuacoes, ids = self._indice.search(consulta, k, params=parametros)
        return [
            (int(i), float(p))
            for i, p in zip(ids[0], pontuacoes[0])
            if filtro.permite(int(i))  # defesa extra: nunca devolver ID fora da lista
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
