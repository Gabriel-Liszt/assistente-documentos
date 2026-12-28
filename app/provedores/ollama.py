"""Modelo de linguagem local via Ollama (https://ollama.com), sem chave de API.

Usa a API nativa do Ollama (POST /api/chat) com a biblioteca padrão, sem dependência extra.
"""

import json
import urllib.error
import urllib.request

from app.provedores.base import ErroRespostaLLM, ProvedorLLM

URL_PADRAO = "http://localhost:11434"


class LLMOllama(ProvedorLLM):
    def __init__(
        self,
        modelo: str,
        url: str = URL_PADRAO,
        tempo_limite: float = 180.0,
        enviar=None,
    ):
        self.modelo = modelo
        self.url = url.rstrip("/")
        self.tempo_limite = tempo_limite
        # `enviar(url, corpo) -> dict` pode ser trocado nos testes, para não precisar do servidor.
        self._enviar = enviar or self._post

    def _post(self, url: str, corpo: dict) -> dict:
        pedido = urllib.request.Request(
            url,
            data=json.dumps(corpo).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(pedido, timeout=self.tempo_limite) as resposta:
                return json.loads(resposta.read().decode("utf-8"))
        except urllib.error.HTTPError as erro:
            detalhe = erro.read().decode("utf-8", "replace")[:200]
            raise ErroRespostaLLM(f"o Ollama respondeu com erro {erro.code}: {detalhe}") from erro
        except (urllib.error.URLError, TimeoutError) as erro:
            raise ErroRespostaLLM(
                f"não foi possível falar com o Ollama em {self.url}; ele está aberto?"
            ) from erro

    def responder(self, sistema: str, mensagem: str) -> str:
        corpo = {
            "model": self.modelo,
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": mensagem},
            ],
            "stream": False,
            # Modelos com raciocínio (ex.: Qwen3) ficam bem mais lentos pensando; aqui não precisa.
            "think": False,
            "options": {"temperature": 0.2},
        }
        resposta = self._enviar(f"{self.url}/api/chat", corpo)
        if resposta.get("done_reason") == "length":
            raise ErroRespostaLLM("a resposta do modelo foi cortada pelo limite de tokens")
        return remover_raciocinio((resposta.get("message") or {}).get("content", ""))


def remover_raciocinio(texto: str) -> str:
    """Tira o raciocínio que alguns modelos deixam vazar no texto da resposta.

    Visto na prática com Qwen3 no Ollama: com "think": false o modelo raciocina mesmo assim,
    e o texto chega como "<raciocínio>...</think>\\n\\n<resposta>", às vezes sem a tag de abertura.
    """
    if "</think>" in texto:
        texto = texto.rsplit("</think>", 1)[1]
    return texto.strip()
