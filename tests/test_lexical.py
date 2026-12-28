import numpy as np

from app.busca import lexical
from app.busca.buscador import Buscador
from app.busca.metadados import RepositorioMetadados
from app.ingestao.divisor import Trecho
from app.provedores.base import ProvedorEmbeddings


class EmbeddingsIguais(ProvedorEmbeddings):
    """Todos os textos têm o mesmo vetor: só o reforço lexical desempata."""

    dimensao = 2

    def _gerar(self, textos):
        return np.ones((len(textos), 2), dtype=np.float32)


def _buscador(peso_lexical):
    b = Buscador(EmbeddingsIguais(), RepositorioMetadados(), peso_lexical=peso_lexical)
    for nome, perfil, texto in [
        ("ferias.md", "tecnico", "As férias têm trinta dias."),
        ("git.md", "tecnico", "Crie uma branch para cada mudança."),
        ("segredo.md", "financeiro", "branch branch branch"),
    ]:
        ids = b.metadados.adicionar_documento(nome, [perfil], [Trecho(nome, texto, None, 0)])
        b.indice.adicionar(ids, b.embeddings.gerar([texto]))
    return b


def test_termos_ignoram_acento_flexao_e_palavras_vazias():
    assert lexical.termos("Como reinicio o SERVIDOR?") == lexical.termos("reinicie servidores")
    assert lexical.termos("de para com") == []


def test_pontuacao_fica_entre_zero_e_um_e_favorece_termo_presente():
    certo, errado = lexical.pontuar("nome da branch", ["use uma branch", "trinta dias de férias"])
    assert 0 < certo < 1
    assert errado == 0


def test_casos_vazios():
    assert lexical.pontuar("branch", []) == []
    assert lexical.pontuar("de para", ["texto"]) == [0.0]
    assert lexical.pontuar("branch", ["", ""]) == [0.0, 0.0]


def test_reforco_coloca_o_termo_exato_em_primeiro():
    resultados = _buscador(0.3).buscar("qual branch?", "tecnico")
    assert [r.trecho.documento for r in resultados] == ["git.md", "ferias.md"]


def test_reforco_nao_traz_trecho_de_outro_perfil():
    for k in (1, 10):
        resultados = _buscador(1.0).buscar("branch", "tecnico", k)
        assert "segredo.md" not in {r.trecho.documento for r in resultados}


def test_conteudo_de_outro_perfil_nao_altera_a_pontuacao():
    com_segredo = _buscador(0.3).buscar("branch", "tecnico")
    isolado = _buscador(0.3)
    isolado.metadados._conexao.execute("DELETE FROM documentos WHERE nome = 'segredo.md'")
    assert com_segredo == isolado.buscar("branch", "tecnico")


def test_peso_zero_desliga_o_reforco():
    pontuacoes = {round(r.pontuacao, 5) for r in _buscador(0).buscar("branch", "tecnico")}
    assert pontuacoes == {1.0}
