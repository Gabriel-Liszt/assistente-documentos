"""Modelo de linguagem via API da Anthropic (Claude)."""

from app.provedores.base import ErroRespostaLLM, ProvedorLLM

# O raciocínio do modelo também conta neste limite, por isso ele é bem maior que a resposta.
MAX_TOKENS = 16000


class LLMAnthropic(ProvedorLLM):
    def __init__(
        self,
        modelo: str,
        chave_api: str | None = None,
        max_tokens: int = MAX_TOKENS,
        cliente=None,
    ):
        if cliente is None:
            try:
                import anthropic
            except ImportError as erro:
                raise RuntimeError(
                    'Instale o SDK da Anthropic: pip install -e ".[anthropic]"'
                ) from erro
            if not chave_api:
                raise RuntimeError("Defina ANTHROPIC_API_KEY no arquivo .env")
            cliente = anthropic.Anthropic(api_key=chave_api)
        self.cliente = cliente
        self.modelo = modelo
        self.max_tokens = max_tokens

    def responder(self, sistema: str, mensagem: str) -> str:
        resposta = self.cliente.messages.create(
            model=self.modelo,
            max_tokens=self.max_tokens,
            system=sistema,
            messages=[{"role": "user", "content": mensagem}],
        )
        if resposta.stop_reason == "max_tokens":
            raise ErroRespostaLLM("a resposta do modelo foi cortada pelo limite de tokens")
        if resposta.stop_reason == "refusal":
            raise ErroRespostaLLM("o modelo recusou responder a esta pergunta")
        # A resposta pode trazer outros tipos de bloco (ex.: raciocínio); usamos só o texto.
        return "".join(bloco.text for bloco in resposta.content if bloco.type == "text")
