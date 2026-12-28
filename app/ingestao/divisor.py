"""Divisão de texto em trechos com sobreposição.

Tenta cortar em fronteiras naturais (parágrafo, frase, espaço) para não partir palavras.
"""

import re
from dataclasses import dataclass

from app.ingestao.carregadores import Pagina

_SEPARADORES = ("\n\n", "\n", ". ", " ")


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


def dividir_paginas(
    paginas: list[Pagina], tamanho: int = 800, sobreposicao: int = 150
) -> list[Trecho]:
    trechos: list[Trecho] = []
    for pagina in paginas:
        for texto in dividir_texto(pagina.texto, tamanho, sobreposicao):
            trechos.append(
                Trecho(
                    documento=pagina.documento,
                    texto=texto,
                    pagina=pagina.pagina,
                    ordem=len(trechos),
                )
            )
    return trechos
