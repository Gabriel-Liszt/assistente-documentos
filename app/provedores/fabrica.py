"""Cria os provedores escolhidos na configuração (imports tardios: só carrega o que for usado)."""

from app.config import Configuracoes
from app.provedores.base import ProvedorEmbeddings, ProvedorLLM


class ProvedorDesconhecido(ValueError):
    pass


def criar_embeddings(config: Configuracoes) -> ProvedorEmbeddings:
    nome = config.provedor_embeddings.lower()
    if nome == "falso":
        from app.provedores.falso import EmbeddingsFalsos

        return EmbeddingsFalsos()
    if nome == "local":
        from app.provedores.locais import EmbeddingsLocais

        return EmbeddingsLocais(config.modelo_embeddings)
    raise ProvedorDesconhecido(f"provedor de embeddings desconhecido: {nome}")


def criar_llm(config: Configuracoes) -> ProvedorLLM:
    nome = config.provedor_llm.lower()
    if nome == "falso":
        from app.provedores.falso import LLMFalso

        return LLMFalso()
    if nome == "anthropic":
        from app.provedores.anthropic import LLMAnthropic

        return LLMAnthropic(config.modelo_llm, config.anthropic_api_key)
    if nome == "openai":
        from app.provedores.openai import LLMOpenAI

        return LLMOpenAI(config.modelo_llm, config.openai_api_key)
    if nome == "ollama":
        from app.provedores.ollama import LLMOllama

        return LLMOllama(config.modelo_llm, config.ollama_url)
    raise ProvedorDesconhecido(f"provedor de modelo de linguagem desconhecido: {nome}")
