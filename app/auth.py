"""Autenticação simples: cada token fixo corresponde a um perfil."""

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.busca.metadados import PERFIL_ADMIN
from app.config import Configuracoes, obter_configuracoes

_esquema = HTTPBearer(auto_error=False, description="Token do perfil")


def obter_perfil(
    credenciais: HTTPAuthorizationCredentials | None = Depends(_esquema),
    config: Configuracoes = Depends(obter_configuracoes),
) -> str:
    if credenciais is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token ausente")
    for token, perfil in config.mapa_tokens().items():
        if secrets.compare_digest(credenciais.credentials.encode(), token.encode()):
            return perfil
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token inválido")


def exigir_admin(perfil: str = Depends(obter_perfil)) -> str:
    if perfil != PERFIL_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "apenas o perfil admin pode fazer isso")
    return perfil
