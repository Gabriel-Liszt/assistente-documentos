"""Provedor Ollama testado sem o servidor: a função de envio é trocada por uma falsa."""

import pytest

from app.config import Configuracoes
from app.provedores.base import ErroRespostaLLM
from app.provedores.fabrica import criar_llm
from app.provedores.ollama import LLMOllama


def _llm(resposta):
    pedidos = []

    def enviar(url, corpo):
        pedidos.append((url, corpo))
        return resposta

    return LLMOllama("qwen3:4b", "http://maquina:11434/", enviar=enviar), pedidos


def test_monta_pedido_e_devolve_texto():
    llm, pedidos = _llm({"message": {"content": "Prazo de 30 dias [1]."}, "done_reason": "stop"})
    assert llm.responder("regras", "pergunta") == "Prazo de 30 dias [1]."
    url, corpo = pedidos[0]
    assert url == "http://maquina:11434/api/chat"
    assert corpo["model"] == "qwen3:4b"
    assert corpo["messages"] == [
        {"role": "system", "content": "regras"},
        {"role": "user", "content": "pergunta"},
    ]
    assert corpo["stream"] is False and corpo["think"] is False


@pytest.mark.parametrize(
    "conteudo",
    [
        "Okay, let me think... the answer is 30.\n</think>\n\nO prazo é de 30 dias [1].",
        "<think>\nraciocínio\n</think>\n\nO prazo é de 30 dias [1].",
        "  O prazo é de 30 dias [1].  ",
    ],
)
def test_raciocinio_que_vaza_e_descartado(conteudo):
    llm, _ = _llm({"message": {"content": conteudo}, "done_reason": "stop"})
    assert llm.responder("regras", "pergunta") == "O prazo é de 30 dias [1]."


def test_resposta_cortada_e_erro():
    llm, _ = _llm({"message": {"content": "meia resp"}, "done_reason": "length"})
    with pytest.raises(ErroRespostaLLM):
        llm.responder("regras", "pergunta")


def test_servidor_desligado_da_erro_claro():
    llm = LLMOllama("qwen3:4b", "http://127.0.0.1:9", tempo_limite=2)
    with pytest.raises(ErroRespostaLLM, match="Ollama"):
        llm.responder("regras", "pergunta")


def test_fabrica_cria_ollama():
    config = Configuracoes(provedor_llm="ollama", modelo_llm="qwen3:4b", ollama_url="http://x:1")
    llm = criar_llm(config)
    assert isinstance(llm, LLMOllama)
    assert (llm.modelo, llm.url) == ("qwen3:4b", "http://x:1")
