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

- **FAISS `IndexIDMap2` + `IndexFlatIP`** com vetores normalizados (similaridade de cosseno).
  Simples, exato e suficiente para o volume do projeto.
- **Filtro antes da busca**: os IDs permitidos para o perfil são obtidos dos metadados e
  passados ao FAISS via `IDSelectorBitmap` (`SearchParameters`). Assim o top-k já vem só
  com trechos permitidos — sem o problema de filtrar depois e sobrar menos que k.
- **Filtro reaproveitado**: o mapa de bits de cada perfil fica em memória e é refeito quando a
  versão do banco muda (`PRAGMA data_version` e `total_changes`), inclusive por outro processo.
- **Reforço lexical**: os 50 trechos permitidos mais similares são reordenados por
  `cosseno + PESO_LEXICAL × BM25` (este entre 0 e 1). O BM25 só vê trechos já filtrados pelo perfil.
- **Markdown dividido por seção**, com o título repetido em cada trecho.
- **Metadados em SQLite**: leve, sem servidor, fácil de inspecionar.
- **Provedores plugáveis**: interfaces `ProvedorEmbeddings` e `ProvedorLLM`. Modelo de
  linguagem: Anthropic ou OpenAI. Embeddings: locais (sentence-transformers). Os dois têm uma
  versão **falsa**, determinística, para testes e para rodar sem chave de API.
- **Fontes = trechos citados**: a API devolve só os trechos que a resposta cita (`[1]`), com a
  numeração original. Resposta vazia, cortada ou recusada pelo modelo vira erro 502.
- **Logs sem conteúdo**: registram perfil, quantidades, pontuação e tempo, nunca o texto das
  perguntas, das respostas e dos documentos, nem os tokens.
- **Sem token padrão**: a aplicação não sobe se `TOKENS` não estiver definido.

## 3. Tecnologias

- Python 3.11+
- FastAPI + Uvicorn
- faiss-cpu
- pydantic / pydantic-settings
- pypdf (PDF), leitura direta para .md e .txt
- sentence-transformers (embeddings locais; dependência opcional, usada por padrão)
- SDKs `anthropic` e `openai` (opcionais, conforme o provedor)
- pytest + httpx (testes)
- ruff (lint/format)

Versões mínimas definidas em `pyproject.toml`.

## 4. Estrutura de pastas

```
assistente-documentos/
├── README.md
├── SPEC.md
├── pyproject.toml
├── .env.example
├── .github/workflows/testes.yml  # testes e lint automáticos
├── LICENSE                # MIT
├── Dockerfile
├── app/
│   ├── main.py            # cria a aplicação FastAPI
│   ├── config.py          # configurações via variáveis de ambiente
│   ├── auth.py            # token → perfil
│   ├── registro.py        # configuração dos logs
│   ├── servicos.py        # monta o assistente a partir da configuração
│   ├── api/
│   │   └── rotas.py
│   ├── ingestao/
│   │   ├── carregadores.py  # PDF, MD, TXT
│   │   └── divisor.py       # divisão em trechos com sobreposição
│   ├── busca/
│   │   ├── buscador.py      # une embeddings, índice e metadados
│   │   ├── indice.py        # wrapper do FAISS
│   │   ├── lexical.py       # BM25
│   │   └── metadados.py     # repositório SQLite
│   ├── provedores/
│   │   ├── base.py          # interfaces
│   │   ├── fabrica.py       # escolhe o provedor pela configuração
│   │   ├── falso.py
│   │   ├── locais.py        # embeddings locais
│   │   ├── openai.py
│   │   └── anthropic.py
│   ├── estatico/index.html  # tela simples
│   └── rag.py             # orquestra busca + prompt + resposta
├── dados/
│   ├── avaliacao/
│   │   ├── perguntas.json   # ajuste da busca
│   │   ├── validacao.json   # escolha do corte
│   │   └── teste.json       # só medição final
│   └── exemplos/
│       ├── financeiro/
│       ├── geral/           # visível para financeiro e técnico
│       └── tecnico/
├── docs/
│   └── demo.gif             # demonstração do README
├── scripts/
│   ├── avaliar.py           # mede a qualidade da busca
│   ├── medir_escala.py      # mede o tempo com muitos trechos
│   └── ingerir_exemplos.py
└── tests/
```

## 5. API

Autenticação: cabeçalho `Authorization: Bearer <token>`. Cada token corresponde a um perfil
(definidos em `TOKENS`, no `.env`). Token ausente ou inválido → 401.

| Método | Rota             | Quem          | Descrição |
|--------|------------------|---------------|-----------|
| POST   | `/documentos`    | admin         | Envia um arquivo + lista de perfis permitidos; ingere e indexa |
| GET    | `/documentos`    | qualquer      | Lista só os documentos visíveis para o perfil |
| POST   | `/perguntas`     | qualquer      | `{ "pergunta": "...", "k": 4 }` → `{ "resposta": "...", "fontes": [...] }` |
| GET    | `/perfil`        | qualquer      | Perfil do token |
| GET    | `/saude`         | público       | Verificação simples |

Se não houver trecho relevante permitido, a resposta diz que não encontrou a informação —
sem revelar se ela existe para outro perfil.

Na ingestão, PDF ilegível ou arquivo sem texto → 422, e nada é gravado; nome repetido → 409.

## 6. Modelo de metadados

Tabela `documentos`:

| Campo       | Tipo    | Observação |
|-------------|---------|------------|
| id          | INTEGER | chave primária |
| nome        | TEXT    | nome do arquivo, único |
| ingerido_em | TEXT    | data e hora em UTC (ISO 8601) |

Tabela `documento_perfis` (um registro por perfil permitido):

| Campo        | Tipo    | Observação |
|--------------|---------|------------|
| documento_id | INTEGER | referência a `documentos` |
| perfil       | TEXT    | ex. `financeiro` |

Tabela `trechos`:

| Campo        | Tipo    | Observação |
|--------------|---------|------------|
| id           | INTEGER | mesmo ID usado no FAISS |
| documento_id | INTEGER | referência a `documentos` |
| pagina       | INTEGER | nulo para MD/TXT |
| ordem        | INTEGER | posição do trecho no documento |
| texto        | TEXT    | conteúdo do trecho |

A quantidade de trechos de cada documento é calculada na consulta.

## 7. Estratégia de testes

- **Isolamento de perfis (prioridade máxima)**: para cada perfil, perguntas sobre conteúdo
  exclusivo de outro perfil nunca retornam trechos dele — verificado nas fontes **e** no
  prompt enviado ao provedor falso.
- Admin recebe trechos de todos os perfis.
- Divisão em trechos: tamanho e sobreposição corretos.
- Carregadores: PDF, MD e TXT de exemplo.
- Fontes: só os trechos citados; lista vazia quando o modelo não encontra a informação.
- API: 401 sem token, 403 em ingestão por perfil não admin, 422 para arquivos ilegíveis ou sem
  texto, formato das respostas.
- Inicialização: a aplicação não sobe sem `TOKENS`.
- Logs: o conteúdo de perguntas, respostas e documentos não aparece.
- Todos os testes rodam offline com o provedor falso, também no GitHub Actions.

**Avaliação da busca** (`scripts/avaliar.py`), separada dos testes por usar o modelo de embeddings
real: acerto em 1º lugar e no top-k, MRR, fração de trechos certos que passam do corte e fração de
perguntas sem resposta barradas. Ajustes usam os conjuntos de ajuste e validação; o de teste serve só
para medir o resultado final. Os testes conferem as métricas e se o gabarito é válido.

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
5. **Docker**: `Dockerfile` incluído já na primeira versão. O modelo de embeddings vem na imagem e é
   carregado ao subir, sem consultar a internet.

Ajustes no plano: a tela simples entra na etapa 6 (junto com as rotas) e o `Dockerfile` na etapa 9.
