"""Configurações lidas de variáveis de ambiente (ou do arquivo .env)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Provedores
    provedor_llm: str = "anthropic"  # anthropic | openai | falso
    modelo_llm: str = "claude-sonnet-5-6"
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None

    provedor_embeddings: str = "local"  # local | falso
    modelo_embeddings: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # Armazenamento
    pasta_dados: Path = Path("dados/indice")

    # Divisão em trechos
    tamanho_trecho: int = 800
    sobreposicao_trecho: int = 150

    # Trechos com similaridade abaixo disto são descartados antes de chamar o modelo
    # (calibrado com o modelo multilíngue nos exemplos: relevantes > 0.4, fora do assunto < 0.21)
    pontuacao_minima: float = 0.3

    # Tokens por perfil (formato: "token1:perfil1,token2:perfil2")
    tokens: str = "token-financeiro:financeiro,token-tecnico:tecnico,token-admin:admin"

    def mapa_tokens(self) -> dict[str, str]:
        mapa: dict[str, str] = {}
        for par in self.tokens.split(","):
            par = par.strip()
            if not par:
                continue
            token, _, perfil = par.partition(":")
            mapa[token.strip()] = perfil.strip()
        return mapa


@lru_cache
def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
