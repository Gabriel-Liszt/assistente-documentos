"""Configuração dos logs da aplicação.

Os logs guardam o que ajuda a investigar problemas (perfil, quantidades, pontuação e tempo), mas
nunca o texto das perguntas, das respostas e dos documentos, nem os tokens de acesso.
"""

import logging

_FORMATO = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configurar_logs(nivel: str) -> None:
    logger = logging.getLogger("app")
    logger.setLevel(nivel.upper())
    if not logger.handlers:
        saida = logging.StreamHandler()
        saida.setFormatter(logging.Formatter(_FORMATO))
        logger.addHandler(saida)
