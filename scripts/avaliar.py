"""Mede a qualidade da busca com um conjunto de perguntas com gabarito.

Avalia só a recuperação (não chama o modelo de linguagem), então roda sem chave de API.
Os documentos de exemplo são indexados em memória, sem tocar no índice da aplicação.

Uso:  python -m scripts.avaliar
"""

import json
from dataclasses import dataclass
from pathlib import Path

from app.busca.buscador import Buscador, Resultado
from app.busca.metadados import RepositorioMetadados
from app.config import obter_configuracoes
from app.provedores.fabrica import criar_embeddings
from scripts.ingerir_exemplos import PASTA_EXEMPLOS, ingerir_exemplos

PASTA_AVALIACAO = PASTA_EXEMPLOS.parent / "avaliacao"
ARQUIVO_PERGUNTAS = PASTA_AVALIACAO / "perguntas.json"  # usadas para ajustar a busca
ARQUIVO_VALIDACAO = PASTA_AVALIACAO / "validacao.json"  # usadas para escolher o corte
ARQUIVO_TESTE = PASTA_AVALIACAO / "teste.json"  # só para medir: não ajustar por elas

CONJUNTOS = {
    "ajuste": ARQUIVO_PERGUNTAS,
    "validação": ARQUIVO_VALIDACAO,
    "teste": ARQUIVO_TESTE,
}
K = 4
CORTES = (0.3, 0.35, 0.4, 0.45, 0.5)


@dataclass(frozen=True)
class ComResposta:
    pergunta: str
    perfil: str
    posicao: int | None  # posição do primeiro trecho com a evidência (None: não veio no top-k)
    pontuacao: float | None


@dataclass(frozen=True)
class SemResposta:
    pergunta: str
    perfil: str
    motivo: str
    melhor_pontuacao: float


@dataclass(frozen=True)
class Avaliacao:
    com_resposta: list[ComResposta]
    sem_resposta: list[SemResposta]

    def acerto_no_topo(self, n: int) -> float:
        acertos = [r.posicao is not None and r.posicao <= n for r in self.com_resposta]
        return sum(acertos) / len(acertos)

    def mrr(self) -> float:
        """Média de 1/posição do trecho certo (0 quando ele não aparece)."""
        return sum(1 / r.posicao if r.posicao else 0 for r in self.com_resposta) / len(
            self.com_resposta
        )

    def evidencia_entregue(self, corte: float) -> float:
        """Fração das perguntas em que o trecho certo passa do corte e chega ao modelo."""
        entregues = [r.pontuacao is not None and r.pontuacao > corte for r in self.com_resposta]
        return sum(entregues) / len(entregues)

    def barradas(self, corte: float, motivo: str | None = None) -> float:
        """Fração das perguntas sem resposta em que nenhum trecho passa do corte."""
        casos = [r for r in self.sem_resposta if motivo in (None, r.motivo)]
        return sum(r.melhor_pontuacao <= corte for r in casos) / len(casos)


def carregar_perguntas(caminho: Path = ARQUIVO_PERGUNTAS) -> dict[str, list[dict[str, str]]]:
    return json.loads(caminho.read_text(encoding="utf-8"))


def contem_evidencia(resultado: Resultado, documento: str, evidencia: str) -> bool:
    texto = " ".join(resultado.trecho.texto.split())  # ignora quebras de linha
    return resultado.trecho.documento == documento and evidencia in texto


def avaliar(
    buscador: Buscador, perguntas: dict[str, list[dict[str, str]]], k: int = K
) -> Avaliacao:
    com_resposta = []
    for caso in perguntas["com_resposta"]:
        posicao, pontuacao = None, None
        for i, r in enumerate(buscador.buscar(caso["pergunta"], caso["perfil"], k), start=1):
            if contem_evidencia(r, caso["documento"], caso["evidencia"]):
                posicao, pontuacao = i, r.pontuacao
                break
        com_resposta.append(ComResposta(caso["pergunta"], caso["perfil"], posicao, pontuacao))
    sem_resposta = []
    for caso in perguntas["sem_resposta"]:
        resultados = buscador.buscar(caso["pergunta"], caso["perfil"], k)
        melhor = max((r.pontuacao for r in resultados), default=0.0)
        sem_resposta.append(SemResposta(caso["pergunta"], caso["perfil"], caso["motivo"], melhor))
    return Avaliacao(com_resposta, sem_resposta)


def relatorio(avaliacao: Avaliacao, corte: float) -> str:
    linhas = [
        f"Perguntas com resposta: {len(avaliacao.com_resposta)}",
        f"  trecho certo em 1º lugar:   {avaliacao.acerto_no_topo(1):.0%}",
        f"  trecho certo entre os {K}:    {avaliacao.acerto_no_topo(K):.0%}",
        f"  MRR:                        {avaliacao.mrr():.2f}",
        f"  chega ao modelo (> {corte}):  {avaliacao.evidencia_entregue(corte):.0%}",
        f"Perguntas sem resposta: {len(avaliacao.sem_resposta)}",
    ]
    for motivo in sorted({r.motivo for r in avaliacao.sem_resposta}):
        linhas.append(f"  barradas, {motivo}: {avaliacao.barradas(corte, motivo):.0%}")
    linhas.append("\nCorte   certo chega ao modelo   sem resposta barradas")
    for c in CORTES:
        linhas.append(f"{c:<8}{avaliacao.evidencia_entregue(c):<24.0%}{avaliacao.barradas(c):.0%}")
    linhas.append("\nFalhas no corte atual:")
    for r in avaliacao.com_resposta:
        if r.pontuacao is None or r.pontuacao <= corte or r.posicao != 1:
            pontos = "fora do top-k" if r.pontuacao is None else f"{r.pontuacao:.2f}"
            linhas.append(f"  [{r.perfil}] {r.pergunta} → posição {r.posicao}, {pontos}")
    for r in avaliacao.sem_resposta:
        if r.melhor_pontuacao > corte:
            linhas.append(f"  [{r.perfil}] {r.pergunta} → não barrada, {r.melhor_pontuacao:.2f}")
    return "\n".join(linhas)


def main() -> None:
    config = obter_configuracoes()
    buscador = Buscador(
        criar_embeddings(config),
        RepositorioMetadados(),
        tamanho_trecho=config.tamanho_trecho,
        sobreposicao_trecho=config.sobreposicao_trecho,
        peso_lexical=config.peso_lexical,
    )
    ingerir_exemplos(buscador)
    print(f"\nEmbeddings: {config.provedor_embeddings} ({config.modelo_embeddings})")
    for nome, arquivo in CONJUNTOS.items():
        print(f"\n=== Conjunto de {nome}")
        print(relatorio(avaliar(buscador, carregar_perguntas(arquivo)), config.pontuacao_minima))


if __name__ == "__main__":
    main()
