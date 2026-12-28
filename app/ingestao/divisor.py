"""Divisão de texto em trechos com sobreposição.

Tenta cortar em fronteiras naturais (parágrafo, frase, espaço) para não partir palavras.
Markdown é dividido antes por seção, para um trecho não misturar assuntos.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from app.ingestao.carregadores import Pagina

_SEPARADORES = ("\n\n", "\n", ". ", " ")
_EXTENSOES_MARKDOWN = {".md", ".markdown"}
_TITULO = re.compile(r"#{1,6}\s+(.+)")


@dataclass(frozen=True)
class Trecho:
    documento: str
    texto: str
    pagina: int | None
    ordem: int


def normalizar(texto: str) -> str:
    texto = texto.replace("\r\n", "\n")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def dividir_texto(texto: str, tamanho: int = 800, sobreposicao: int = 150) -> list[str]:
    if tamanho <= 0:
        raise ValueError("tamanho deve ser positivo")
    if not 0 <= sobreposicao < tamanho:
        raise ValueError("sobreposicao deve estar entre 0 e tamanho - 1")

    texto = normalizar(texto)
    if not texto:
        return []
    if len(texto) <= tamanho:
        return [texto]

    trechos: list[str] = []
    inicio = 0
    while inicio < len(texto):
        fim = min(inicio + tamanho, len(texto))
        if fim < len(texto):
            fim = _melhor_corte(texto, inicio, fim)
        trecho = texto[inicio:fim].strip()
        if trecho:
            trechos.append(trecho)
        if fim >= len(texto):
            break
        proximo = fim - sobreposicao
        # começa o próximo trecho numa fronteira de palavra
        espaco = texto.find(" ", proximo, fim)
        if espaco != -1:
            proximo = espaco + 1
        inicio = max(proximo, inicio + 1)
    return trechos


def _melhor_corte(texto: str, inicio: int, fim: int) -> int:
    """Procura o separador mais "forte" na segunda metade da janela."""
    minimo = inicio + (fim - inicio) // 2
    for separador in _SEPARADORES:
        posicao = texto.rfind(separador, minimo, fim)
        if posicao != -1:
            return posicao + len(separador)
    return fim


def dividir_secoes(texto: str) -> list[tuple[str, str]]:
    """Separa um Markdown em pares (título, corpo).

    Um título sem corpo é juntado ao da seção seguinte, para o texto dele não se perder.
    """
    secoes: list[tuple[str, str]] = []
    titulos: list[str] = []
    corpo: list[str] = []
    em_codigo = False

    def fechar() -> None:
        conteudo = "\n".join(corpo).strip()
        if conteudo:
            secoes.append((" > ".join(titulos), conteudo))
            titulos.clear()
        corpo.clear()

    for linha in texto.splitlines():
        if linha.lstrip().startswith(("```", "~~~")):
            em_codigo = not em_codigo
        titulo = None if em_codigo else _TITULO.match(linha)
        if titulo:
            fechar()
            titulos.append(titulo[1].strip())
        else:
            corpo.append(linha)
    fechar()
    if titulos:  # sobrou título no fim, sem corpo
        secoes.append(("", " > ".join(titulos)))
    return secoes


def dividir_markdown(texto: str, tamanho: int = 800, sobreposicao: int = 150) -> list[str]:
    """Divide por seção e repete o título em cada trecho da seção."""
    trechos: list[str] = []
    for titulo, corpo in dividir_secoes(texto):
        prefixo = f"{titulo}\n\n" if titulo else ""
        if len(prefixo) > tamanho // 2:  # título enorme: trata como texto comum
            prefixo, corpo = "", prefixo + corpo
        disponivel = tamanho - len(prefixo)
        partes = dividir_texto(corpo, disponivel, min(sobreposicao, disponivel // 2))
        trechos.extend(prefixo + parte for parte in partes)
    return trechos


def dividir_paginas(
    paginas: list[Pagina], tamanho: int = 800, sobreposicao: int = 150
) -> list[Trecho]:
    trechos: list[Trecho] = []
    for pagina in paginas:
        markdown = Path(pagina.documento).suffix.lower() in _EXTENSOES_MARKDOWN
        dividir = dividir_markdown if markdown else dividir_texto
        for texto in dividir(pagina.texto, tamanho, sobreposicao):
            trechos.append(
                Trecho(
                    documento=pagina.documento,
                    texto=texto,
                    pagina=pagina.pagina,
                    ordem=len(trechos),
                )
            )
    return trechos
