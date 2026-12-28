import itertools

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.ingestao.carregadores import FormatoNaoSuportado, Pagina, carregar
from app.ingestao.divisor import dividir_markdown, dividir_paginas, dividir_secoes, dividir_texto

# --- carregadores ---------------------------------------------------------------


def test_carrega_markdown(tmp_path):
    arquivo = tmp_path / "politica.md"
    arquivo.write_text("# Política\n\nReembolso em até 30 dias.", encoding="utf-8")
    paginas = carregar(arquivo)
    assert paginas == [
        Pagina(documento="politica.md", texto="# Política\n\nReembolso em até 30 dias.")
    ]


def test_carrega_txt_vazio_retorna_lista_vazia(tmp_path):
    arquivo = tmp_path / "vazio.txt"
    arquivo.write_text("   \n", encoding="utf-8")
    assert carregar(arquivo) == []


def test_formato_nao_suportado(tmp_path):
    arquivo = tmp_path / "planilha.xlsx"
    arquivo.write_bytes(b"x")
    with pytest.raises(FormatoNaoSuportado):
        carregar(arquivo)


def _criar_pdf(caminho, textos):
    escritor = PdfWriter()
    for texto in textos:
        pagina = escritor.add_blank_page(width=300, height=300)
        fonte = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        pagina[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): fonte})}
        )
        conteudo = DecodedStreamObject()
        conteudo.set_data(f"BT /F1 12 Tf 20 250 Td ({texto}) Tj ET".encode("latin-1"))
        pagina[NameObject("/Contents")] = escritor._add_object(conteudo)
    with open(caminho, "wb") as f:
        escritor.write(f)


def test_carrega_pdf_com_numero_de_pagina(tmp_path):
    arquivo = tmp_path / "relatorio.pdf"
    _criar_pdf(arquivo, ["Receita do trimestre", "Custos operacionais"])
    paginas = carregar(arquivo)
    assert [p.pagina for p in paginas] == [1, 2]
    assert "Receita" in paginas[0].texto
    assert "Custos" in paginas[1].texto
    assert all(p.documento == "relatorio.pdf" for p in paginas)


# --- divisor --------------------------------------------------------------------


def test_texto_curto_vira_um_trecho():
    assert dividir_texto("Olá mundo.", tamanho=100, sobreposicao=10) == ["Olá mundo."]


def test_texto_vazio_nao_gera_trechos():
    assert dividir_texto("  \n\n ", tamanho=100, sobreposicao=10) == []


def test_trechos_respeitam_tamanho_maximo():
    texto = " ".join(f"palavra{i}" for i in range(500))
    trechos = dividir_texto(texto, tamanho=120, sobreposicao=30)
    assert len(trechos) > 1
    assert all(len(t) <= 120 for t in trechos)


def test_trechos_tem_sobreposicao_e_cobrem_todo_o_texto():
    texto = " ".join(f"p{i}" for i in range(300))
    trechos = dividir_texto(texto, tamanho=100, sobreposicao=30)
    palavras_originais = texto.split()
    vistas = {p for t in trechos for p in t.split()}
    assert vistas == set(palavras_originais)
    for anterior, atual in itertools.pairwise(trechos):
        assert set(anterior.split()) & set(atual.split()), "deveria haver sobreposição"


def test_nao_corta_palavras_ao_meio():
    texto = " ".join(["paralelepipedo"] * 100)
    for trecho in dividir_texto(texto, tamanho=90, sobreposicao=20):
        assert all(p == "paralelepipedo" for p in trecho.split())


def test_prefere_cortar_em_paragrafo():
    paragrafo1 = "Primeiro parágrafo " * 4
    paragrafo2 = "Segundo parágrafo " * 4
    texto = paragrafo1.strip() + "\n\n" + paragrafo2.strip()
    trechos = dividir_texto(texto, tamanho=len(paragrafo1) + 10, sobreposicao=0)
    assert trechos[0] == paragrafo1.strip()


def test_markdown_e_dividido_por_secao_com_titulo():
    texto = "# Guia\n\nIntrodução.\n\n## Férias\n\nTrinta dias.\n\n## Contatos\n\nFale conosco."
    assert dividir_markdown(texto) == [
        "Guia\n\nIntrodução.",
        "Férias\n\nTrinta dias.",
        "Contatos\n\nFale conosco.",
    ]


def test_secao_longa_repete_o_titulo_e_respeita_o_tamanho():
    trechos = dividir_markdown("## Prazos\n\n" + "palavra " * 200, tamanho=200, sobreposicao=40)
    assert len(trechos) > 1
    assert all(t.startswith("Prazos\n\n") and len(t) <= 200 for t in trechos)


def test_titulos_sem_corpo_nao_se_perdem():
    assert dividir_secoes("# Guia\n## Férias\nTrinta dias.\n## Fim") == [
        ("Guia > Férias", "Trinta dias."),
        ("", "Fim"),
    ]


def test_comentario_em_bloco_de_codigo_nao_e_titulo():
    texto = "## Uso\n\n```bash\n# instala\npip install x\n```"
    assert [titulo for titulo, _ in dividir_secoes(texto)] == ["Uso"]


def test_so_markdown_e_dividido_por_secao():
    pagina = Pagina(documento="notas.txt", texto="# A\n\num\n\n# B\n\ndois")
    assert len(dividir_paginas([pagina])) == 1


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        dividir_texto("abc", tamanho=0)
    with pytest.raises(ValueError):
        dividir_texto("abc", tamanho=10, sobreposicao=10)


def test_dividir_paginas_preserva_origem_e_ordem():
    paginas = [
        Pagina(documento="a.pdf", texto="x " * 200, pagina=1),
        Pagina(documento="a.pdf", texto="y " * 200, pagina=2),
    ]
    trechos = dividir_paginas(paginas, tamanho=100, sobreposicao=10)
    assert {t.pagina for t in trechos} == {1, 2}
    assert [t.ordem for t in trechos] == list(range(len(trechos)))
    assert all(t.documento == "a.pdf" for t in trechos)
