"""Rotas da API."""

import logging
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.auth import exigir_admin, obter_perfil
from app.busca.metadados import DocumentoDuplicado
from app.ingestao.carregadores import EXTENSOES_SUPORTADAS, DocumentoInvalido, FormatoNaoSuportado
from app.provedores.base import ErroRespostaLLM
from app.rag import Assistente
from app.servicos import obter_assistente

TAMANHO_MAXIMO_ARQUIVO = 20 * 1024 * 1024  # 20 MB

logger = logging.getLogger(__name__)
roteador = APIRouter()


# --- modelos ---------------------------------------------------------------------


class PedidoPergunta(BaseModel):
    pergunta: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=4, ge=1, le=10)


class FonteSaida(BaseModel):
    numero: int
    documento: str
    pagina: int | None
    trecho: str
    pontuacao: float


class RespostaPergunta(BaseModel):
    resposta: str
    fontes: list[FonteSaida]


class DocumentoSaida(BaseModel):
    nome: str
    perfis: list[str]
    trechos: int
    ingerido_em: str


class IngestaoSaida(BaseModel):
    nome: str
    perfis: list[str]
    trechos: int


class PerfilSaida(BaseModel):
    perfil: str


# --- rotas -----------------------------------------------------------------------


@roteador.get("/perfil", response_model=PerfilSaida, tags=["acesso"])
def perfil_atual(perfil: str = Depends(obter_perfil)):
    return PerfilSaida(perfil=perfil)


@roteador.post("/perguntas", response_model=RespostaPergunta, tags=["perguntas"])
async def perguntar(
    pedido: PedidoPergunta,
    perfil: str = Depends(obter_perfil),
    assistente: Assistente = Depends(obter_assistente),
):
    if not pedido.pergunta.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "a pergunta não pode ser vazia")
    try:
        resultado = await run_in_threadpool(assistente.perguntar, pedido.pergunta, perfil, pedido.k)
    except ErroRespostaLLM as erro:
        logger.warning("resposta do modelo descartada: perfil=%s motivo=%s", perfil, erro)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(erro)) from erro
    return RespostaPergunta(
        resposta=resultado.resposta,
        fontes=[FonteSaida(**vars(f)) for f in resultado.fontes],
    )


@roteador.get("/documentos", response_model=list[DocumentoSaida], tags=["documentos"])
def listar_documentos(
    perfil: str = Depends(obter_perfil),
    assistente: Assistente = Depends(obter_assistente),
):
    return [
        DocumentoSaida(**vars(d)) for d in assistente.buscador.metadados.listar_documentos(perfil)
    ]


@roteador.post(
    "/documentos",
    response_model=IngestaoSaida,
    status_code=status.HTTP_201_CREATED,
    tags=["documentos"],
)
async def ingerir_documento(
    arquivo: UploadFile = File(...),
    perfis: str = Form(..., description="Perfis separados por vírgula, ex.: financeiro,tecnico"),
    _admin: str = Depends(exigir_admin),
    assistente: Assistente = Depends(obter_assistente),
):
    nome = Path(arquivo.filename or "").name
    extensao = Path(nome).suffix.lower()
    if not nome or extensao not in EXTENSOES_SUPORTADAS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"formatos aceitos: {', '.join(sorted(EXTENSOES_SUPORTADAS))}",
        )
    lista_perfis = sorted({p.strip().lower() for p in perfis.split(",") if p.strip()})
    if not lista_perfis:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "informe pelo menos um perfil")

    conteudo = await arquivo.read(TAMANHO_MAXIMO_ARQUIVO + 1)
    if len(conteudo) > TAMANHO_MAXIMO_ARQUIVO:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "arquivo maior que 20 MB")

    with tempfile.TemporaryDirectory() as pasta:
        caminho = Path(pasta) / f"upload{extensao}"
        caminho.write_bytes(conteudo)
        try:
            trechos = await run_in_threadpool(
                assistente.buscador.ingerir_arquivo, caminho, lista_perfis, nome
            )
        except DocumentoDuplicado as erro:
            raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
        except FormatoNaoSuportado as erro:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(erro)) from erro
        except DocumentoInvalido as erro:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from erro
        except UnicodeDecodeError as erro:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "o arquivo de texto precisa estar em UTF-8"
            ) from erro
    return IngestaoSaida(nome=nome, perfis=lista_perfis, trechos=trechos)
