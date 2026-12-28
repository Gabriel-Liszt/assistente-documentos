"""Mede o tempo da busca com muitos trechos sintéticos, em memória.

Os vetores são aleatórios: serve para medir tempo, não qualidade. Não inclui o tempo de gerar o
embedding da pergunta nem o do modelo de linguagem.

Uso:  python -m scripts.medir_escala
"""

import statistics
import time

import numpy as np

from app.busca.buscador import Buscador
from app.busca.metadados import RepositorioMetadados
from app.ingestao.divisor import Trecho
from app.provedores.base import ProvedorEmbeddings

TAMANHOS = (1_000, 10_000, 100_000, 200_000)
TRECHOS_POR_DOCUMENTO = 100
REPETICOES = 15


class EmbeddingsAleatorios(ProvedorEmbeddings):
    dimensao = 384  # a mesma do modelo local padrão

    def __init__(self) -> None:
        self._rng = np.random.default_rng(0)

    def _gerar(self, textos: list[str]) -> np.ndarray:
        return self._rng.normal(size=(len(textos), self.dimensao))


def montar(total: int) -> Buscador:
    """Metade dos documentos vai para cada perfil."""
    buscador = Buscador(EmbeddingsAleatorios(), RepositorioMetadados())
    for numero in range(total // TRECHOS_POR_DOCUMENTO):
        nome = f"doc-{numero}.txt"
        trechos = [
            Trecho(nome, f"Trecho {i} do documento {numero}, sobre prazos e regras. " * 6, None, i)
            for i in range(TRECHOS_POR_DOCUMENTO)
        ]
        perfil = "financeiro" if numero % 2 else "tecnico"
        ids = buscador.metadados.adicionar_documento(nome, [perfil], trechos)
        buscador.indice.adicionar(ids, buscador.embeddings.gerar([t.texto for t in trechos]))
    return buscador


def medir(buscador: Buscador, perfil: str) -> tuple[float, float]:
    """Tempo em ms da primeira busca (monta o filtro) e a mediana das seguintes."""
    tempos = []
    for _ in range(REPETICOES + 1):
        inicio = time.perf_counter()
        buscador.buscar("Qual o prazo previsto nas regras?", perfil)
        tempos.append((time.perf_counter() - inicio) * 1000)
    return tempos[0], statistics.median(tempos[1:])


def main() -> None:
    print(f"{'trechos':>8}  {'perfil':<12}{'1ª busca':>10}{'seguintes':>11}  (ms)")
    for total in TAMANHOS:
        buscador = montar(total)
        for perfil in ("financeiro", "admin"):
            primeira, seguintes = medir(buscador, perfil)
            print(f"{total:>8}  {perfil:<12}{primeira:>10.1f}{seguintes:>11.1f}")


if __name__ == "__main__":
    main()
