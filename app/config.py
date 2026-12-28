"""Configurações lidas de variáveis de ambiente (ou do arquivo .env)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Provedores
    provedor_llm: str = "anthropic"  # anthropic | openai | ollama | falso
    modelo_llm: str = "claude-sonnet-5-6"
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    ollama_url: str = "http://localhost:11434"

    provedor_embeddings: str = "local"  # local | falso
    modelo_embeddings: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # Logs: DEBUG | INFO | WARNING | ERROR
    nivel_log: str = "INFO"

    # Armazenamento
    pasta_dados: Path = Path("dados/indice")

    # Divisão em trechos
    tamanho_trecho: int = 800
    sobreposicao_trecho: int = 150

    # Peso das palavras em comum (BM25) somado à similaridade; 0 desliga
    peso_lexical: float = 0.3

    # Trechos com pontuação abaixo disto são descartados antes de chamar o modelo
    # (o efeito de cada corte é medido por scripts/avaliar.py; veja a tabela no README)
    pontuacao_minima: float = 0.35

    # Tokens por perfil (formato: "token1:perfil1,token2:perfil2").
    # Sem valor padrão de propósito: um token conhecido no código daria acesso a qualquer um.
    tokens: str = ""

    def mapa_tokens(self) -> dict[str, str]:
        mapa: dict[str, str] = {}
        for par in self.tokens.split(","):
            par = par.strip()
            if not par:
                continue
            token, _, perfil = par.partition(":")
            token, perfil = token.strip(), perfil.strip()
            if not token or not perfil:
                # não mostra o valor, que pode conter um token
                raise ValueError("TOKENS inválido: use o formato token:perfil,token:perfil")
            mapa[token] = perfil
        return mapa

    def exigir_tokens(self) -> None:
        if not self.mapa_tokens():
            raise RuntimeError("Defina TOKENS no arquivo .env (veja o .env.example)")


@lru_cache
def obter_configuracoes() -> Configuracoes:
    return Configuracoes()
