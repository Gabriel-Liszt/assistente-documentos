import pytest
from fastapi.testclient import TestClient

from app.busca.buscador import Buscador
from app.config import Configuracoes, obter_configuracoes
from app.main import app
from app.provedores.falso import EmbeddingsFalsos, LLMFalso
from app.rag import RESPOSTA_SEM_CONTEXTO, Assistente
from app.servicos import obter_assistente

FIN = {"Authorization": "Bearer t-fin"}
TEC = {"Authorization": "Bearer t-tec"}
ADM = {"Authorization": "Bearer t-adm"}


@pytest.fixture
def contexto(tmp_path):
    config = Configuracoes(tokens="t-fin:financeiro,t-tec:tecnico,t-adm:admin")
    buscador = Buscador.abrir(EmbeddingsFalsos(), tmp_path / "dados")
    llm = LLMFalso(resposta="Resposta [1].")
    assistente = Assistente(buscador, llm, pontuacao_minima=0.0)
    app.dependency_overrides[obter_configuracoes] = lambda: config
    app.dependency_overrides[obter_assistente] = lambda: assistente
    cliente = TestClient(app)

    def enviar(nome, conteudo, perfis, cabecalho=ADM):
        return cliente.post(
            "/documentos",
            headers=cabecalho,
            files={"arquivo": (nome, conteudo, "text/plain")},
            data={"perfis": perfis},
        )

    yield cliente, enviar, llm, tmp_path
    app.dependency_overrides.clear()


def test_sem_token_e_401(contexto):
    cliente, *_ = contexto
    assert cliente.post("/perguntas", json={"pergunta": "oi"}).status_code == 401
    assert cliente.get("/documentos").status_code == 401


def test_token_invalido_e_401(contexto):
    cliente, *_ = contexto
    resposta = cliente.get("/documentos", headers={"Authorization": "Bearer errado"})
    assert resposta.status_code == 401


def test_perfil_atual(contexto):
    cliente, *_ = contexto
    assert cliente.get("/perfil", headers=TEC).json() == {"perfil": "tecnico"}


def test_apenas_admin_ingere(contexto):
    _, enviar, *_ = contexto
    assert enviar("a.md", b"texto", "financeiro", cabecalho=FIN).status_code == 403


def test_ingestao_e_listagem_por_perfil(contexto):
    cliente, enviar, *_ = contexto
    r = enviar("orcamento.md", "O orçamento anual é de 2 milhões.".encode(), "Financeiro")
    assert r.status_code == 201
    assert r.json() == {"nome": "orcamento.md", "perfis": ["financeiro"], "trechos": 1}
    enviar("servidor.txt", b"Reinicie o servidor pelo painel.", "tecnico")

    assert [d["nome"] for d in cliente.get("/documentos", headers=FIN).json()] == ["orcamento.md"]
    assert [d["nome"] for d in cliente.get("/documentos", headers=TEC).json()] == ["servidor.txt"]
    assert len(cliente.get("/documentos", headers=ADM).json()) == 2


def test_pergunta_respeita_perfil(contexto):
    cliente, enviar, llm, _ = contexto
    enviar("orcamento.md", "O orçamento anual é de 2 milhões.".encode(), "financeiro")
    enviar("servidor.txt", b"Reinicie o servidor pelo painel.", "tecnico")

    r = cliente.post("/perguntas", headers=FIN, json={"pergunta": "qual o orçamento anual?"})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["resposta"] == "Resposta [1]."
    assert {f["documento"] for f in corpo["fontes"]} == {"orcamento.md"}

    cliente.post(
        "/perguntas", headers=FIN, json={"pergunta": "como reiniciar o servidor?", "k": 10}
    )
    assert all("servidor.txt" not in mensagem for _, mensagem in llm.chamadas)


def test_perfil_sem_documentos_recebe_resposta_neutra(contexto):
    cliente, enviar, *_ = contexto
    enviar("servidor.txt", b"Reinicie o servidor pelo painel.", "tecnico")
    r = cliente.post("/perguntas", headers=FIN, json={"pergunta": "como reiniciar o servidor?"})
    assert r.json() == {"resposta": RESPOSTA_SEM_CONTEXTO, "fontes": []}


def test_validacoes_de_ingestao(contexto):
    _, enviar, *_ = contexto
    assert enviar("planilha.xlsx", b"x", "financeiro").status_code == 415
    assert enviar("a.md", b"x", " , ").status_code == 422
    assert enviar("latin1.txt", "ação".encode("latin-1"), "tecnico").status_code == 422
    assert enviar("a.md", b"conteudo", "tecnico").status_code == 201
    assert enviar("a.md", b"conteudo", "tecnico").status_code == 409


def test_pdf_corrompido_e_422(contexto):
    _, enviar, *_ = contexto
    r = enviar("quebrado.pdf", b"isto nao e um pdf", "tecnico")
    assert r.status_code == 422
    assert "PDF" in r.json()["detail"]


def test_arquivo_sem_texto_e_recusado_e_nao_ocupa_o_nome(contexto):
    cliente, enviar, *_ = contexto
    assert enviar("notas.txt", b"  \n", "tecnico").status_code == 422
    assert cliente.get("/documentos", headers=ADM).json() == []
    assert enviar("notas.txt", b"agora com texto", "tecnico").status_code == 201


def test_resposta_inutilizavel_do_modelo_e_502(contexto):
    cliente, enviar, llm, _ = contexto
    enviar("servidor.txt", b"Reinicie o servidor pelo painel.", "tecnico")
    llm.resposta = "  "
    r = cliente.post("/perguntas", headers=TEC, json={"pergunta": "reiniciar o servidor"})
    assert r.status_code == 502


def test_validacoes_de_pergunta(contexto):
    cliente, *_ = contexto
    assert cliente.post("/perguntas", headers=FIN, json={"pergunta": ""}).status_code == 422
    assert cliente.post("/perguntas", headers=FIN, json={"pergunta": "   "}).status_code == 422
    assert (
        cliente.post("/perguntas", headers=FIN, json={"pergunta": "x", "k": 50}).status_code == 422
    )


def test_dados_persistem_entre_reinicios(contexto):
    _, enviar, _, tmp_path = contexto
    enviar("orcamento.md", "O orçamento anual é de 2 milhões.".encode(), "financeiro")
    reaberto = Buscador.abrir(EmbeddingsFalsos(), tmp_path / "dados")
    assert reaberto.indice.tamanho == 1
    assert reaberto.buscar("orçamento anual", "financeiro")[0].trecho.documento == "orcamento.md"


def test_tela_e_servida(contexto):
    cliente, *_ = contexto
    r = cliente.get("/")
    assert r.status_code == 200
    assert "Assistente de Documentos" in r.text


def test_tela_tem_sugestoes_e_um_teste_de_acesso_por_perfil(contexto):
    # As sugestões guiam quem chega sem saber o que perguntar (ex.: um recrutador).
    # Cada perfil comum precisa de uma pergunta "bloqueio" sobre documento de outro perfil.
    import re

    cliente, *_ = contexto
    html = cliente.get("/").text
    bloco = html[html.index("const SUGESTOES") : html.index("function mostrarSugestoes")]
    for perfil in ("financeiro", "tecnico", "admin"):
        assert re.search(rf"\b{perfil}: \[", bloco), perfil
    assert bloco.count('"bloqueio"') == 2
