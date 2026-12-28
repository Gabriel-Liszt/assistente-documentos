from fastapi.testclient import TestClient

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
