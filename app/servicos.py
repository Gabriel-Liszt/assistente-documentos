"""Monta o assistente a partir da configuração (uma instância por processo)."""

from functools import lru_cache

from app.busca.buscador import Buscador
from app.config import obter_configuracoes
from app.provedores.fabrica import criar_embeddings, criar_llm
from app.rag import Assistente


@lru_cache
def obter_assistente() -> Assistente:
    config = obter_configuracoes()
    buscador = Buscador.abrir(
        criar_embeddings(config),
        config.pasta_dados,
        tamanho_trecho=config.tamanho_trecho,
        sobreposicao_trecho=config.sobreposicao_trecho,
        peso_lexical=config.peso_lexical,
    )
    return Assistente(buscador, criar_llm(config), config.pontuacao_minima)
