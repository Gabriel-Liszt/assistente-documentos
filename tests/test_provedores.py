import numpy as np

from app.provedores.falso import EmbeddingsFalsos, LLMFalso


def test_embeddings_tem_formato_e_norma_corretos():
    provedor = EmbeddingsFalsos(dimensao=64)
    vetores = provedor.gerar(["reembolso de despesas", "servidor fora do ar"])
    assert vetores.shape == (2, 64)
    assert vetores.dtype == np.float32
    assert np.allclose(np.linalg.norm(vetores, axis=1), 1.0)


def test_embeddings_sao_deterministicos():
    provedor = EmbeddingsFalsos()
    a = provedor.gerar(["orçamento anual"])
    b = provedor.gerar(["orçamento anual"])
    assert np.array_equal(a, b)


def test_textos_parecidos_ficam_mais_proximos():
    provedor = EmbeddingsFalsos()
    consulta, parecido, diferente = provedor.gerar(
        [
            "qual o prazo de reembolso de despesas?",
            "o reembolso de despesas tem prazo de 30 dias",
            "reinicie o servidor de banco de dados",
        ]
    )
    assert consulta @ parecido > consulta @ diferente


def test_ignora_acentos_e_maiusculas():
    provedor = EmbeddingsFalsos()
    a, b = provedor.gerar(["Orçamento", "orcamento"])
    assert np.allclose(a, b)


def test_lista_vazia():
    provedor = EmbeddingsFalsos(dimensao=32)
    assert provedor.gerar([]).shape == (0, 32)


def test_texto_sem_palavras_nao_gera_nan():
    vetor = EmbeddingsFalsos().gerar(["!!"])
    assert not np.isnan(vetor).any()


def test_llm_falso_cita_os_trechos_recebidos():
    mensagem = '<trecho numero="1" origem="a">x</trecho><trecho numero="2" origem="b">y</trecho>'
    assert "[1][2]" in LLMFalso().responder("sistema", mensagem)


def test_llm_falso_guarda_chamadas():
    llm = LLMFalso(resposta="ok")
    assert llm.responder("sistema", "pergunta") == "ok"
    assert llm.chamadas == [("sistema", "pergunta")]
