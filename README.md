# Assistente de Documentos com Acesso por Perfil

API que responde perguntas sobre documentos internos **citando as fontes**, e que respeita o
perfil de quem pergunta: o financeiro só enxerga documentos financeiros, o técnico só os técnicos,
e o admin enxerga tudo.

> **Projeto de estudo.** Escrito do zero, inspirado em experiência profissional com RAG.
> Não contém código nem documentos de nenhuma empresa — todos os dados são fictícios.

## O que este projeto demonstra

- **RAG** (geração aumentada por recuperação) com citação de fontes.
- **FAISS** com **filtro por metadados aplicado dentro da busca**: os IDs permitidos ao perfil
  são passados ao FAISS (`IDSelectorBatch`), então o top-k já vem só com trechos permitidos.
  Nenhum trecho de outro perfil chega ao prompt — e isso é verificado nos testes.
- **FastAPI** com autenticação por token, validações e uma tela web simples.
- **Embeddings locais** (sentence-transformers, modelo multilíngue), sem enviar documentos
  para fora só para indexar.
- **Provedores plugáveis**: Claude (padrão), OpenAI ou um provedor simulado para testes.
- Cuidados de segurança: resposta neutra quando não há contexto (não revela se a informação
  existe para outro perfil) e instrução para tratar o conteúdo dos documentos como dado,
  nunca como ordem.

## Arquitetura

```mermaid
flowchart LR
    D[Documentos<br/>PDF · MD · TXT] --> I[Ingestão<br/>leitura e divisão em trechos]
    I --> E[Embeddings locais]
    E --> F[(Índice FAISS)]
    I --> M[(Metadados SQLite<br/>documento · página · perfis)]

    P[Pergunta + token] --> A[Autenticação<br/>token → perfil]
    A --> B[Busca filtrada<br/>só IDs do perfil]
    M -- IDs permitidos --> B
    F --> B
    B --> L[Claude<br/>resposta com citações]
    L --> R[Resposta + fontes]
```

## Como rodar

Requisitos: Python 3.11 ou mais novo.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,anthropic,local]"

copy .env.example .env        # e preencha ANTHROPIC_API_KEY
python -m scripts.ingerir_exemplos
uvicorn app.main:app --reload
```

Abra <http://localhost:8000> e entre com um dos tokens do `.env`
(`token-financeiro`, `token-tecnico` ou `token-admin`).
A documentação interativa da API fica em <http://localhost:8000/docs>.

**Sem chave de API?** Use `PROVEDOR_LLM=falso` no `.env`: a busca e as fontes funcionam de
verdade, e a resposta vem simulada.

### Com Docker

```bash
docker build -t assistente-documentos .
docker run --rm --env-file .env -v assistente-dados:/app/dados/indice \
    assistente-documentos python -m scripts.ingerir_exemplos
docker run --rm -p 8000:8000 --env-file .env -v assistente-dados:/app/dados/indice \
    assistente-documentos
```

## API

Todas as rotas (menos `/saude` e a tela) exigem `Authorization: Bearer <token>`.

| Método | Rota          | Quem     | Descrição |
|--------|---------------|----------|-----------|
| GET    | `/perfil`     | qualquer | Perfil do token |
| POST   | `/perguntas`  | qualquer | `{"pergunta": "...", "k": 4}` → resposta e fontes |
| GET    | `/documentos` | qualquer | Documentos visíveis para o perfil |
| POST   | `/documentos` | admin    | Envia arquivo (`arquivo`) e perfis (`perfis=financeiro,tecnico`) |
| GET    | `/saude`      | público  | Verificação simples |

Exemplo:

```bash
curl -X POST http://localhost:8000/perguntas \
  -H "Authorization: Bearer token-financeiro" \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Qual o prazo para pedir reembolso?"}'
```

```json
{
  "resposta": "O pedido deve ser feito em até 30 dias corridos após a despesa [1].",
  "fontes": [
    {"numero": 1, "documento": "politica-de-reembolso.md", "pagina": null,
     "trecho": "## 3. Prazos\n\nO pedido de reembolso deve ser feito em até 30 dias...",
     "pontuacao": 0.741}
  ]
}
```

## Configuração

Tudo por variáveis de ambiente (veja `.env.example`):

| Variável              | Padrão | Descrição |
|-----------------------|--------|-----------|
| `PROVEDOR_LLM`        | `anthropic` | `anthropic`, `openai` ou `falso` |
| `MODELO_LLM`          | `claude-sonnet-5-6` | Modelo de linguagem |
| `PROVEDOR_EMBEDDINGS` | `local` | `local` ou `falso` |
| `MODELO_EMBEDDINGS`   | `paraphrase-multilingual-MiniLM-L12-v2` | Modelo do sentence-transformers |
| `PONTUACAO_MINIMA`    | `0.3` | Similaridade mínima para um trecho ir ao modelo |
| `TAMANHO_TRECHO` / `SOBREPOSICAO_TRECHO` | `800` / `150` | Divisão em trechos (caracteres) |
| `TOKENS`              | três tokens de exemplo | `token:perfil` separados por vírgula |

## Testes

```powershell
pytest
```

Os testes rodam offline, com embeddings e modelo simulados. Os mais importantes são os de
**isolamento de perfis**: para cada perfil, verificam que nenhum trecho de outro perfil aparece
nas fontes **nem no prompt** enviado ao modelo.

## Estrutura

```
app/
├── api/rotas.py          rotas da API
├── auth.py               token → perfil
├── busca/
│   ├── indice.py         FAISS com filtro por IDs
│   ├── metadados.py      SQLite: documentos, perfis e trechos
│   └── buscador.py       ingestão e busca filtrada
├── ingestao/             leitura de PDF/MD/TXT e divisão em trechos
├── provedores/           Claude, OpenAI, embeddings locais e simulados
├── rag.py                prompt, resposta e fontes
└── estatico/index.html   tela simples
dados/exemplos/           documentos fictícios por perfil
scripts/                  ingestão dos exemplos
tests/
```

## Limitações e próximos passos

- Tokens fixos por perfil servem para demonstração; em produção, usar OAuth/JWT.
- Um documento pertence a perfis inteiros; permissões por usuário ou por seção ficam para depois.
- Não há remoção nem atualização de documentos ainda.
- Avaliação automática da qualidade das respostas (conjunto de perguntas com gabarito).
