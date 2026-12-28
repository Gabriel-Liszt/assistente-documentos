# Assistente de Documentos com Acesso por Perfil

> Versão de estudo, escrita do zero e com dados fictícios. Em construção — veja `SPEC.md`.

## Rodando localmente

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
uvicorn app.main:app --reload
```
