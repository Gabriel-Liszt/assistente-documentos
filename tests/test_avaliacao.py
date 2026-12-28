import itertools

import pytest

from app.busca.buscador import Buscador
from app.busca.metadados import PERFIL_ADMIN, RepositorioMetadados
from app.provedores.falso import EmbeddingsFalsos
from scripts.avaliar import (
    CONJUNTOS,
    Avaliacao,
    ComResposta,
    SemResposta,
    avaliar,
    carregar_perguntas,
    contem_evidencia,
    relatorio,
)
from scripts.ingerir_exemplos import ingerir_exemplos

PERGUNTAS = carregar_perguntas()
TODOS = {nome: carregar_perguntas(arquivo) for nome, arquivo in CONJUNTOS.items()}


@pytest.fixture(scope="module")
def buscador():
    b = Buscador(EmbeddingsFalsos(), RepositorioMetadados())
    ingerir_exemplos(b)
    return b


@pytest.mark.parametrize(
    "caso",
    [caso for conjunto in TODOS.values() for caso in conjunto["com_resposta"]],
    ids=lambda c: c["pergunta"],
)
def test_gabarito_aponta_para_trecho_visivel_ao_perfil(buscador, caso):
    todos = buscador.buscar(caso["pergunta"], caso["perfil"], k=100)
    assert any(contem_evidencia(r, caso["documento"], caso["evidencia"]) for r in todos)


def test_conjuntos_nao_repetem_perguntas():
    def textos(conjunto):
        return {c["pergunta"] for grupo in conjunto.values() for c in grupo}

    for a, b in itertools.combinations(TODOS.values(), 2):
        assert not textos(a) & textos(b)


def test_perguntas_de_outro_perfil_tem_perfil_restrito():
    motivos = {c["motivo"] for c in PERGUNTAS["sem_resposta"]}
    assert motivos == {"outro perfil", "fora do assunto"}
    assert all(c["perfil"] != PERFIL_ADMIN for c in PERGUNTAS["sem_resposta"])


def test_metricas():
    avaliacao = Avaliacao(
        com_resposta=[
            ComResposta("a", "tecnico", 1, 0.8),
            ComResposta("b", "tecnico", 2, 0.3),
            ComResposta("c", "tecnico", None, None),
            ComResposta("d", "tecnico", 1, 0.5),
        ],
        sem_resposta=[
            SemResposta("e", "tecnico", "outro perfil", 0.4),
            SemResposta("f", "tecnico", "fora do assunto", 0.1),
        ],
    )
    assert avaliacao.acerto_no_topo(1) == 0.5
    assert avaliacao.acerto_no_topo(4) == 0.75
    assert avaliacao.mrr() == pytest.approx(0.625)
    # o corte é estrito, como no Assistente: pontuação igual ao corte não passa
    assert avaliacao.evidencia_entregue(0.3) == 0.5
    assert avaliacao.barradas(0.3) == 0.5
    assert avaliacao.barradas(0.3, "outro perfil") == 0.0
    assert avaliacao.barradas(0.4, "outro perfil") == 1.0


def test_avaliacao_roda_de_ponta_a_ponta(buscador):
    avaliacao = avaliar(buscador, PERGUNTAS)
    assert len(avaliacao.com_resposta) == len(PERGUNTAS["com_resposta"])
    assert "MRR" in relatorio(avaliacao, 0.3)
