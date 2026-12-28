"""Leitura de documentos em PDF, Markdown e texto puro."""

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

EXTENSOES_SUPORTADAS = {".pdf", ".md", ".markdown", ".txt"}


@dataclass(frozen=True)
class Pagina:
    """Um pedaço de texto de um documento, com a página de origem (None se não houver)."""

    documento: str
    texto: str
    pagina: int | None = None


class FormatoNaoSuportado(ValueError):
    pass


class DocumentoInvalido(ValueError):
    """O arquivo tem um formato aceito, mas não dá para aproveitar o conteúdo."""


def carregar(caminho: str | Path) -> list[Pagina]:
    caminho = Path(caminho)
    extensao = caminho.suffix.lower()
    if extensao not in EXTENSOES_SUPORTADAS:
        raise FormatoNaoSuportado(f"Formato não suportado: {extensao or '(sem extensão)'}")
    if extensao == ".pdf":
        return _carregar_pdf(caminho)
    return _carregar_texto(caminho)


def _carregar_texto(caminho: Path) -> list[Pagina]:
    texto = caminho.read_text(encoding="utf-8")
    if not texto.strip():
        return []
    return [Pagina(documento=caminho.name, texto=texto, pagina=None)]


def _carregar_pdf(caminho: Path) -> list[Pagina]:
    try:
        return _extrair_paginas(caminho)
    except Exception as erro:
        # Um PDF malformado pode gerar vários tipos de erro no pypdf, não só os da biblioteca.
        raise DocumentoInvalido(
            "não foi possível ler o PDF (arquivo corrompido ou protegido por senha)"
        ) from erro


def _extrair_paginas(caminho: Path) -> list[Pagina]:
    leitor = PdfReader(str(caminho))
    paginas: list[Pagina] = []
    for numero, pagina in enumerate(leitor.pages, start=1):
        texto = pagina.extract_text() or ""
        if texto.strip():
            paginas.append(Pagina(documento=caminho.name, texto=texto, pagina=numero))
    return paginas
