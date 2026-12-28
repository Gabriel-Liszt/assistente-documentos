"""Ponto de entrada da aplicação FastAPI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.rotas import roteador
from app.config import obter_configuracoes
from app.registro import configurar_logs
from app.servicos import obter_assistente

PASTA_ESTATICA = Path(__file__).parent / "estatico"


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI) -> AsyncIterator[None]:
    config = obter_configuracoes()
    config.exigir_tokens()  # sem tokens, a aplicação não sobe
    configurar_logs(config.nivel_log)
    obter_assistente()  # carrega os modelos agora, e não na primeira pergunta
    yield


app = FastAPI(
    title="Assistente de Documentos",
    description="Responde perguntas sobre documentos respeitando o perfil de acesso. Projeto de estudo.",
    version="0.1.0",
    lifespan=ciclo_de_vida,
)
app.include_router(roteador)


@app.get("/saude", tags=["infra"])
def saude() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def tela() -> FileResponse:
    return FileResponse(PASTA_ESTATICA / "index.html")
