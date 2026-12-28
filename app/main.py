"""Ponto de entrada da aplicação FastAPI."""

from fastapi import FastAPI

app = FastAPI(
    title="Assistente de Documentos",
    description="Responde perguntas sobre documentos respeitando o perfil de acesso. Projeto de estudo.",
    version="0.1.0",
)


@app.get("/saude", tags=["infra"])
def saude() -> dict[str, str]:
    return {"status": "ok"}
