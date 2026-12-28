"""Ponto de entrada da aplicação FastAPI."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.rotas import roteador

PASTA_ESTATICA = Path(__file__).parent / "estatico"

app = FastAPI(
    title="Assistente de Documentos",
    description="Responde perguntas sobre documentos respeitando o perfil de acesso. Projeto de estudo.",
    version="0.1.0",
)
app.include_router(roteador)


@app.get("/saude", tags=["infra"])
def saude() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def tela() -> FileResponse:
    return FileResponse(PASTA_ESTATICA / "index.html")
