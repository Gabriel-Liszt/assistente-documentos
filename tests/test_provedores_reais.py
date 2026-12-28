"""Provedores reais testados com clientes simulados (sem rede e sem chave de API)."""

from types import SimpleNamespace

import numpy as np
import pytest

from app.config import Configuracoes
from app.provedores.anthropic import LLMAnthropic
from app.provedores.base import ErroRespostaLLM
from app.provedores.fabrica import ProvedorDesconhecido, criar_embeddings, criar_llm
from app.provedores.falso import EmbeddingsFalsos, LLMFalso
from app.provedores.locais import EmbeddingsLocais
from app.provedores.openai import LLMOpenAI


class _MensagensAnthropic:
    def __init__(self, stop_reason="end_turn"):
        self.pedidos = []
        self.stop_reason = stop_reason

    def create(self, **pedido):
        self.pedidos.append(pedido)
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[
                SimpleNamespace(type="thinking", thinking="raciocínio interno"),
                SimpleNamespace(type="text", text="O prazo é de 30 dias "),
                SimpleNamespace(type="text", text="[1]."),
            ],
        )


def test_anthropic_monta_pedido_e_usa_so_texto():
    mensagens = _MensagensAnthropic()
    llm = LLMAnthropic("claude-sonnet-5-6", cliente=SimpleNamespace(messages=mensagens))
    assert llm.responder("regras", "pergunta") == "O prazo é de 30 dias [1]."
    pedido = mensagens.pedidos[0]
    assert pedido["model"] == "claude-sonnet-5-6"
    assert pedido["system"] == "regras"
    assert pedido["messages"] == [{"role": "user", "content": "pergunta"}]
    assert pedido["max_tokens"] > 0


@pytest.mark.parametrize("motivo", ["max_tokens", "refusal"])
def test_anthropic_nao_devolve_resposta_cortada_ou_recusada(motivo):
    cliente = SimpleNamespace(messages=_MensagensAnthropic(stop_reason=motivo))
    with pytest.raises(ErroRespostaLLM):
        LLMAnthropic("claude-sonnet-5-6", cliente=cliente).responder("regras", "pergunta")


def test_anthropic_sem_chave_da_erro_claro():
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        LLMAnthropic("claude-sonnet-5-6", chave_api=None)


def test_openai_monta_pedido():
    pedidos = []

    def create(**pedido):
        pedidos.append(pedido)
        return SimpleNamespace(output_text="resposta")

    cliente = SimpleNamespace(responses=SimpleNamespace(create=create))
    llm = LLMOpenAI("modelo-x", cliente=cliente)
    assert llm.responder("regras", "pergunta") == "resposta"
    assert pedidos[0] == {"model": "modelo-x", "instructions": "regras", "input": "pergunta"}


class _ModeloLocal:
    def get_sentence_embedding_dimension(self):
        return 3

    def encode(self, textos, **opcoes):
        assert opcoes["normalize_embeddings"] is True
        return np.array([[3.0, 4.0, 0.0]] * len(textos))


def test_embeddings_locais_usam_o_modelo_e_normalizam():
    emb = EmbeddingsLocais("qualquer", modelo=_ModeloLocal())
    assert emb.dimensao == 3
    vetores = emb.gerar(["a", "b"])
    assert vetores.shape == (2, 3)
    assert np.allclose(vetores[0], [0.6, 0.8, 0.0])


def test_fabrica_cria_provedores_falsos():
    config = Configuracoes(provedor_llm="falso", provedor_embeddings="falso")
    assert isinstance(criar_llm(config), LLMFalso)
    assert isinstance(criar_embeddings(config), EmbeddingsFalsos)


def test_fabrica_recusa_provedor_desconhecido():
    with pytest.raises(ProvedorDesconhecido):
        criar_llm(Configuracoes(provedor_llm="inexistente"))
    with pytest.raises(ProvedorDesconhecido):
        criar_embeddings(Configuracoes(provedor_embeddings="inexistente"))


def test_modelo_padrao_e_o_claude_sonnet():
    config = Configuracoes(_env_file=None)
    assert config.provedor_llm == "anthropic"
    assert config.modelo_llm == "claude-sonnet-5-6"
    assert config.provedor_embeddings == "local"
