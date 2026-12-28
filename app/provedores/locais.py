"""Embeddings locais com sentence-transformers (sem custo e sem enviar dados para fora)."""

import numpy as np

from app.provedores.base import ProvedorEmbeddings


class EmbeddingsLocais(ProvedorEmbeddings):
    def __init__(self, nome_modelo: str, modelo=None):
        if modelo is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as erro:
                raise RuntimeError(
                    'Instale os embeddings locais: pip install -e ".[local]"'
                ) from erro
            modelo = SentenceTransformer(nome_modelo)
        self.modelo = modelo
        # o nome do método mudou entre versões do sentence-transformers
        obter_dimensao = (
            getattr(modelo, "get_embedding_dimension", None)
            or modelo.get_sentence_embedding_dimension
        )
        self.dimensao = int(obter_dimensao())

    def _gerar(self, textos: list[str]) -> np.ndarray:
        return self.modelo.encode(
            textos,
            batch_size=32,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
