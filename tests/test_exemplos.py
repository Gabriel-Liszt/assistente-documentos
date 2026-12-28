from app.busca.buscador import Buscador
from app.busca.metadados import RepositorioMetadados
from app.provedores.falso import EmbeddingsFalsos
from scripts.ingerir_exemplos import ingerir_exemplos


def _buscador():
    b = Buscador(EmbeddingsFalsos(), RepositorioMetadados())
    ingerir_exemplos(b)
    return b


def test_todos_os_exemplos_sao_ingeridos():
    b = _buscador()
    nomes = {d.nome for d in b.metadados.listar_documentos("admin")}
    assert nomes == {
        "politica-de-reembolso.md",
        "orcamento-2026.md",
        "procedimento-de-incidentes.md",
        "padroes-de-codigo.md",
        "guia-do-colaborador.md",
    }


def test_perfis_dos_exemplos():
    b = _buscador()
    financeiro = {d.nome for d in b.metadados.listar_documentos("financeiro")}
    tecnico = {d.nome for d in b.metadados.listar_documentos("tecnico")}
    assert "orcamento-2026.md" in financeiro and "orcamento-2026.md" not in tecnico
    assert "padroes-de-codigo.md" in tecnico and "padroes-de-codigo.md" not in financeiro
    assert "guia-do-colaborador.md" in financeiro & tecnico


def test_rodar_de_novo_nao_duplica():
    b = _buscador()
    assert ingerir_exemplos(b) == {}
    assert len(b.metadados.listar_documentos("admin")) == 5


def test_pergunta_realista_encontra_o_documento_certo():
    b = _buscador()
    resultados = b.buscar("qual o prazo para pedir reembolso de despesas?", "financeiro", k=1)
    assert resultados[0].trecho.documento == "politica-de-reembolso.md"
