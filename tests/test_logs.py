import logging

import pytest

from app.busca.buscador import Buscador
from app.busca.metadados import RepositorioMetadados
from app.provedores.falso import EmbeddingsFalsos, LLMFalso
from app.rag import Assistente
from app.registro import configurar_logs


@pytest.fixture
def assistente(tmp_path):
    (tmp_path / "a.txt").write_text("O orçamento sigiloso é de 2 milhões.", encoding="utf-8")
    buscador = Buscador(EmbeddingsFalsos(), RepositorioMetadados())
    buscador.ingerir_arquivo(tmp_path / "a.txt", ["financeiro"])
    return Assistente(buscador, LLMFalso("Resposta reservada [1]."))


def test_log_da_pergunta_tem_metricas_e_nao_tem_conteudo(assistente, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        assistente.perguntar("qual o orçamento?", "financeiro")
    assert "perfil=financeiro" in caplog.text
    assert "citados=1" in caplog.text
    for reservado in ("qual o orçamento", "sigiloso", "2 milhões", "Resposta reservada"):
        assert reservado not in caplog.text


def test_log_registra_pergunta_sem_contexto(assistente, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        assistente.perguntar("qual o orçamento?", "tecnico")
    assert "sem contexto" in caplog.text


def test_configurar_logs_nao_duplica_a_saida():
    logger = logging.getLogger("app")
    antes, nivel = list(logger.handlers), logger.level
    try:
        configurar_logs("info")
        configurar_logs("warning")
        assert len(logger.handlers) == max(1, len(antes))
        assert logger.level == logging.WARNING
    finally:
        logger.handlers[:] = antes
        logger.setLevel(nivel)
