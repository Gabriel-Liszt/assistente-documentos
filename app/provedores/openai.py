"""Modelo de linguagem via API da OpenAI (alternativa opcional)."""

from app.provedores.base import ProvedorLLM


class LLMOpenAI(ProvedorLLM):
    def __init__(self, modelo: str, chave_api: str | None = None, cliente=None):
        if cliente is None:
            try:
                import openai
            except ImportError as erro:
                raise RuntimeError('Instale o SDK da OpenAI: pip install -e ".[openai]"') from erro
            if not chave_api:
                raise RuntimeError("Defina OPENAI_API_KEY no arquivo .env")
            cliente = openai.OpenAI(api_key=chave_api)
        self.cliente = cliente
        self.modelo = modelo

    def responder(self, sistema: str, mensagem: str) -> str:
        resposta = self.cliente.responses.create(
            model=self.modelo,
            instructions=sistema,
            input=mensagem,
        )
        return resposta.output_text
