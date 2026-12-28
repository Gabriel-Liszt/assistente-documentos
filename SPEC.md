# Assistente de Documentos com Acesso por Perfil — Especificação

> Projeto de estudo para portfólio. Escrito do zero, com dados 100% fictícios.
> Inspirado em experiência profissional com RAG, FAISS, filtro por metadados e FastAPI.

## 1. Objetivo

Uma API que responde perguntas sobre um conjunto de documentos, citando as fontes,
e que respeita o perfil de quem pergunta: cada perfil só enxerga os documentos
liberados para ele. O filtro de permissão acontece **na busca**, antes de qualquer
trecho chegar ao modelo de linguagem — nenhum conteúdo de outro perfil pode vazar
nem para o prompt.

Perfis iniciais:

| Perfil     | Enxerga                               |
|------------|---------------------------------------|
| financeiro | documentos com `perfis` contendo `financeiro` |
| tecnico    | documentos com `perfis` contendo `tecnico`    |
| admin      | todos os documentos                   |

## 2. Arquitetura

```
             ┌──────────────┐
 documentos ─►  Ingestão    │  carrega → divide em trechos → embeddings
             └──────┬───────┘
                    ▼
             ┌──────────────┐      ┌──────────────────────┐
             │ Índice FAISS │◄────►│ Metadados (SQLite)   │
             └──────┬───────┘      │ id → doc, página,    │
                    │              │ perfis, texto        │
                    ▼              └──────────────────────┘
 pergunta ─► Busca filtrada por perfil (IDSelector do FAISS)
                    ▼
             Montagem do prompt com os trechos permitidos
                    ▼
             Modelo de linguagem → resposta + fontes citadas
```

Decisões:

- **FAISS `IndexIDMap` + `IndexFlatIP`** com vetores normalizados (similaridade de cosseno).
  Simples, exato e suficiente para o volume do projeto.
- **Filtro antes da busca**: os IDs permitidos para o perfil são obtidos dos metadados e
  passados ao FAISS via `IDSelectorBatch` (`SearchParameters`). Assim o top-k já vem só
  com trechos permitidos — sem o problema de filtrar depois e sobrar menos que k.
- **Metadados em SQLite**: leve, sem servidor, fácil de inspecionar.
- **Provedores plugáveis**: interfaces `EmbeddingProvider` e `LLMProvider`, com
  implementações para OpenAI, Anthropic, e uma versão **falsa/local** determinística
  para testes e para rodar sem chave de API.

## 3. Tecnologias

- Python 3.11+
- FastAPI + Uvicorn
- faiss-cpu
- pydantic / pydantic-settings
- pypdf (PDF), leitura direta para .md e .txt
- sentence-transformers (embeddings locais, opcional)
- pytest + httpx (testes)
- ruff (lint/format)

Versões exatas fixadas em `pyproject.toml` na etapa 1.

## 4. Estrutura de pastas

```
assistente-documentos/
├── README.md
├── SPEC.md
├── pyproject.toml
├── .env.example
├── app/
│   ├── main.py            # cria a aplicação FastAPI
│   ├── config.py          # configurações via variáveis de ambiente
│   ├── auth.py            # token → perfil
│   ├── api/
│   │   └── rotas.py
│   ├── ingestao/
│   │   ├── carregadores.py  # PDF, MD, TXT
│   │   └── divisor.py       # divisão em trechos com sobreposição
│   ├── busca/
│   │   ├── indice.py        # wrapper do FAISS
│   │   └── metadados.py     # repositório SQLite
│   ├── provedores/
│   │   ├── base.py
│   │   ├── falso.py
│   │   ├── openai.py
│   │   └── anthropic.py
│   └── rag.py             # orquestra busca + prompt + resposta
├── dados/
│   └── exemplos/
│       ├── financeiro/
│       └── tecnico/
├── scripts/
│   └── ingerir_exemplos.py
└── tests/
```

## 5. API

Autenticação: cabeçalho `Authorization: Bearer <token>`. Cada token corresponde a um perfil
(definidos no `.env`). Token inválido → 401.

| Método | Rota             | Quem          | Descrição |
|--------|------------------|---------------|-----------|
| POST   | `/documentos`    | admin         | Envia um arquivo + lista de perfis permitidos; ingere e indexa |
| GET    | `/documentos`    | qualquer      | Lista só os documentos visíveis para o perfil |
| POST   | `/perguntas`     | qualquer      | `{ "pergunta": "...", "k": 4 }` → `{ "resposta": "...", "fontes": [...] }` |
| GET    | `/saude`         | público       | Verificação simples |

Se não houver trecho relevante permitido, a resposta diz que não encontrou a informação —
sem revelar se ela existe para outro perfil.

## 6. Modelo de metadados

Tabela `trechos`:

| Campo       | Tipo    | Observação |
|-------------|---------|------------|
| id          | INTEGER | mesmo ID usado no FAISS |
| documento   | TEXT    | nome do arquivo |
| pagina      | INTEGER | nulo para MD/TXT |
| perfis      | TEXT    | lista JSON, ex. `["financeiro"]` |
| texto       | TEXT    | conteúdo do trecho |

Tabela `documentos`: id, nome, perfis, data de ingestão, quantidade de trechos.

## 7. Estratégia de testes

- **Isolamento de perfis (prioridade máxima)**: para cada perfil, perguntas sobre conteúdo
  exclusivo de outro perfil nunca retornam trechos dele — verificado nas fontes **e** no
  prompt enviado ao provedor falso.
- Admin recebe trechos de todos os perfis.
- Divisão em trechos: tamanho e sobreposição corretos.
- Carregadores: PDF, MD e TXT de exemplo.
- API: 401 sem token, 403 em ingestão por perfil não admin, formato das respostas.
- Todos os testes rodam offline com o provedor falso.

## 8. Plano de implementação

1. Esqueleto do projeto, `pyproject.toml`, configuração, rota `/saude`, pytest rodando.
2. Carregadores e divisor de trechos, com testes.
3. Provedores (interface + falso), com testes.
4. Índice FAISS + metadados SQLite + busca filtrada por perfil, com testes de isolamento.
5. Orquestração RAG com citação de fontes.
6. Autenticação por token e rotas da API, com testes.
7. Documentos fictícios de exemplo e script de ingestão.
8. Provedores reais (OpenAI / Anthropic / sentence-transformers).
9. README com instruções, diagrama e aviso de projeto de estudo.

## 9. Decisões tomadas

1. **Provedor padrão do modelo de linguagem**: Anthropic (o provedor falso continua sendo usado nos testes).
2. **Embeddings**: locais, com sentence-transformers (modelo multilíngue, bom em português).
3. **Idioma dos documentos de exemplo**: português.
4. **Interface**: API + uma tela web simples (escolher perfil/token, fazer pergunta, ver resposta e fontes), servida pelo próprio FastAPI.
5. **Docker**: `Dockerfile` incluído já na primeira versão.

Ajustes no plano: a tela simples entra na etapa 6 (junto com as rotas) e o `Dockerfile` na etapa 9.
