import sqlite3

import numpy as np
import pytest

from app.busca.buscador import Buscador
from app.busca.indice import FiltroIds, IndiceVetorial
from app.busca.metadados import DocumentoDuplicado, RepositorioMetadados
from app.ingestao.divisor import Trecho
from app.provedores.falso import EmbeddingsFalsos

FINANCEIRO = (
    "Política de reembolso: despesas de viagem são reembolsadas em até 30 dias. "
    "O orçamento anual do departamento é de 2 milhões de reais."
)
TECNICO = (
    "Procedimento de reinício do servidor: acesse o painel, pare o serviço de banco "
    "de dados e reinicie o servidor de aplicação."
)
SEGREDO_FINANCEIRO = "orçamento anual"
SEGREDO_TECNICO = "reinicie o servidor"


@pytest.fixture
def buscador(tmp_path):
    (tmp_path / "financeiro.md").write_text(FINANCEIRO, encoding="utf-8")
    (tmp_path / "tecnico.md").write_text(TECNICO, encoding="utf-8")
    (tmp_path / "geral.md").write_text("Horário de funcionamento: das 8h às 18h.", encoding="utf-8")
    b = Buscador(
        EmbeddingsFalsos(), RepositorioMetadados(), tamanho_trecho=200, sobreposicao_trecho=20
    )
    b.ingerir_arquivo(tmp_path / "financeiro.md", ["financeiro"])
    b.ingerir_arquivo(tmp_path / "tecnico.md", ["tecnico"])
    b.ingerir_arquivo(tmp_path / "geral.md", ["financeiro", "tecnico"])
    return b


def _documentos(resultados):
    return {r.trecho.documento for r in resultados}


# --- isolamento de perfis (prioridade máxima) ------------------------------------


@pytest.mark.parametrize(
    "pergunta",
    [
        "como reiniciar o servidor de banco de dados?",
        "procedimento de reinício do servidor",
        "qual o horário?",
        "qualquer coisa",
    ],
)
def test_financeiro_nunca_ve_documento_tecnico(buscador, pergunta):
    resultados = buscador.buscar(pergunta, "financeiro", k=10)
    assert "tecnico.md" not in _documentos(resultados)
    assert all(SEGREDO_TECNICO not in r.trecho.texto for r in resultados)


@pytest.mark.parametrize(
    "pergunta",
    ["qual o orçamento anual?", "política de reembolso de despesas", "qualquer coisa"],
)
def test_tecnico_nunca_ve_documento_financeiro(buscador, pergunta):
    resultados = buscador.buscar(pergunta, "tecnico", k=10)
    assert "financeiro.md" not in _documentos(resultados)
    assert all(SEGREDO_FINANCEIRO not in r.trecho.texto for r in resultados)


def test_perfil_desconhecido_nao_ve_nada(buscador):
    assert buscador.buscar("orçamento anual", "visitante", k=10) == []


def test_admin_ve_todos(buscador):
    resultados = buscador.buscar("qualquer coisa", "admin", k=10)
    assert _documentos(resultados) == {"financeiro.md", "tecnico.md", "geral.md"}


def test_documento_compartilhado_aparece_para_os_dois(buscador):
    for perfil in ("financeiro", "tecnico"):
        assert "geral.md" in _documentos(buscador.buscar("horário de funcionamento", perfil))


def test_top_k_vem_cheio_mesmo_com_filtro(buscador):
    # o filtro é aplicado dentro do FAISS: não "sobra menos que k" por filtrar depois
    resultados = buscador.buscar("servidor", "financeiro", k=2)
    assert len(resultados) == 2


def test_resultado_mais_relevante_vem_primeiro(buscador):
    resultados = buscador.buscar("política de reembolso de despesas de viagem", "financeiro")
    assert resultados[0].trecho.documento == "financeiro.md"
    pontuacoes = [r.pontuacao for r in resultados]
    assert pontuacoes == sorted(pontuacoes, reverse=True)


def test_documento_novo_aparece_na_busca_seguinte(buscador, tmp_path):
    assert "novo.md" not in _documentos(buscador.buscar("férias", "tecnico", k=10))
    (tmp_path / "novo.md").write_text("Regras de férias.", encoding="utf-8")
    buscador.ingerir_arquivo(tmp_path / "novo.md", ["tecnico"])
    assert "novo.md" in _documentos(buscador.buscar("férias", "tecnico", k=10))
    assert "novo.md" not in _documentos(buscador.buscar("férias", "financeiro", k=10))


def test_permissao_revogada_por_outro_processo_vale_na_hora(tmp_path):
    (tmp_path / "a.md").write_text(TECNICO, encoding="utf-8")
    b = Buscador.abrir(EmbeddingsFalsos(), tmp_path / "dados")
    b.ingerir_arquivo(tmp_path / "a.md", ["tecnico"])
    assert b.buscar("servidor", "tecnico")

    outra = sqlite3.connect(tmp_path / "dados" / "metadados.db")
    with outra:
        outra.execute("DELETE FROM documento_perfis WHERE perfil = 'tecnico'")
    outra.close()
    assert b.buscar("servidor", "tecnico") == []


def test_filtro_e_reaproveitado_enquanto_nada_muda(buscador, monkeypatch):
    buscador.buscar("servidor", "tecnico")
    monkeypatch.setattr(buscador.metadados, "ids_permitidos", lambda _: pytest.fail("refez"))
    assert buscador.buscar("servidor", "tecnico")


# --- metadados -------------------------------------------------------------------


def test_listar_documentos_por_perfil(buscador):
    def nomes(perfil):
        return [d.nome for d in buscador.metadados.listar_documentos(perfil)]

    assert nomes("financeiro") == ["financeiro.md", "geral.md"]
    assert nomes("tecnico") == ["geral.md", "tecnico.md"]
    assert nomes("admin") == ["financeiro.md", "geral.md", "tecnico.md"]
    assert nomes("visitante") == []
    geral = next(d for d in buscador.metadados.listar_documentos("admin") if d.nome == "geral.md")
    assert geral.perfis == ["financeiro", "tecnico"]


def test_perfis_sao_normalizados():
    repo = RepositorioMetadados()
    repo.adicionar_documento("a.md", [" Financeiro ", "financeiro"], [Trecho("a.md", "x", None, 0)])
    assert repo.listar_documentos("admin")[0].perfis == ["financeiro"]
    assert len(repo.ids_permitidos("FINANCEIRO")) == 1


def test_documento_sem_perfil_e_recusado():
    with pytest.raises(ValueError):
        RepositorioMetadados().adicionar_documento("a.md", [], [])


def test_documento_duplicado_e_recusado():
    repo = RepositorioMetadados()
    repo.adicionar_documento("a.md", ["tecnico"], [])
    with pytest.raises(DocumentoDuplicado):
        repo.adicionar_documento("a.md", ["tecnico"], [])


# --- índice ----------------------------------------------------------------------


def test_indice_respeita_ids_permitidos():
    indice = IndiceVetorial(4)
    indice.adicionar([10, 11, 12, 13], np.eye(4, dtype=np.float32))
    consulta = np.array([1, 0, 0, 0], dtype=np.float32)
    assert [i for i, _ in indice.buscar(consulta, 4, FiltroIds([12, 13]))] in ([12, 13], [13, 12])
    assert indice.buscar(consulta, 4, FiltroIds([])) == []


def test_filtro_bate_com_os_ids_em_volume():
    rng = np.random.default_rng(0)
    vetores = rng.normal(size=(1000, 8)).astype(np.float32)
    indice = IndiceVetorial(8)
    indice.adicionar(list(range(1, 1001)), vetores)
    permitidos = [int(i) for i in rng.choice(np.arange(1, 901), size=300, replace=False)]
    filtro = FiltroIds(permitidos)
    for consulta in vetores[:20]:
        # pede mais do que existe: tem que devolver todos os permitidos, e só eles
        encontrados = [i for i, _ in indice.buscar(consulta, 1000, filtro)]
        assert sorted(encontrados) == sorted(permitidos)


def test_filtro_nao_permite_ids_fora_da_faixa():
    filtro = FiltroIds([3, 8])
    assert [i for i in range(-2, 20) if filtro.permite(i)] == [3, 8]


def test_indice_salva_e_carrega(tmp_path):
    indice = IndiceVetorial(4)
    indice.adicionar([7], np.array([[0, 1, 0, 0]], dtype=np.float32))
    indice.salvar(tmp_path / "indice.faiss")
    carregado = IndiceVetorial.carregar(tmp_path / "indice.faiss")
    assert carregado.tamanho == 1
    assert carregado.buscar(np.array([0, 1, 0, 0], dtype=np.float32), 1, FiltroIds([7]))[0][0] == 7


def test_indice_recusa_dimensao_errada():
    with pytest.raises(ValueError):
        IndiceVetorial(4).adicionar([1], np.ones((1, 3), dtype=np.float32))
