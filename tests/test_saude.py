import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Configuracoes
from app.main import app


def test_saude_responde_ok():
    cliente = TestClient(app)
    resposta = cliente.get("/saude")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_mapa_tokens_le_pares():
    config = Configuracoes(tokens="a:financeiro, b:tecnico ,c:admin")
    assert config.mapa_tokens() == {"a": "financeiro", "b": "tecnico", "c": "admin"}


@pytest.mark.parametrize("valor", ["token-solto", ":admin", "token:"])
def test_tokens_malformados_sao_recusados(valor):
    with pytest.raises(ValueError, match="TOKENS"):
        Configuracoes(tokens=valor).mapa_tokens()


def test_nao_ha_token_padrao(monkeypatch):
    monkeypatch.delenv("TOKENS", raising=False)
    assert Configuracoes(_env_file=None).mapa_tokens() == {}


def test_aplicacao_nao_sobe_sem_tokens(monkeypatch):
    monkeypatch.setattr(main, "obter_configuracoes", lambda: Configuracoes(tokens=""))
    with pytest.raises(RuntimeError, match="TOKENS"), TestClient(app):
        pass


def test_aplicacao_sobe_com_tokens(monkeypatch):
    monkeypatch.setattr(main, "obter_configuracoes", lambda: Configuracoes(tokens="a:admin"))
    carregou = []
    monkeypatch.setattr(main, "obter_assistente", lambda: carregou.append(True))
    with TestClient(app) as cliente:
        assert carregou  # o modelo é carregado ao subir, não na primeira pergunta
        assert cliente.get("/saude").status_code == 200
