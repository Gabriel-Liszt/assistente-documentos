# Assistente de Documentos com Acesso por Perfil

API que responde perguntas sobre documentos internos **citando as fontes**, e que respeita o
perfil de quem pergunta: o financeiro só enxerga documentos financeiros, o técnico só os técnicos,
e o admin enxerga tudo.

> **Projeto de estudo.** Escrito do zero, inspirado em experiência profissional com RAG.
> Não contém código nem documentos de nenhuma empresa — todos os dados são fictícios.

![A mesma pergunta em dois perfis: o financeiro recebe os trechos do orçamento; o técnico recebe "Não encontrei essa informação".](docs/demo.gif)

*A mesma pergunta em dois perfis. O financeiro recebe os trechos do orçamento; o técnico não recebe
nada. Gravado sem chave de API: a busca e as fontes são reais, e o texto da resposta é simulado.*

## O que este projeto demonstra

- **RAG** (geração aumentada por recuperação) com citação de fontes.
- **FAISS** com **filtro por metadados aplicado dentro da busca**: os IDs permitidos ao perfil
  são passados ao FAISS (`IDSelectorBitmap`), então o top-k já vem só com trechos permitidos.
  Nenhum trecho de outro perfil chega ao prompt — e isso é verificado nos testes.
- **Busca híbrida e medida**: embeddings com reforço lexical (BM25), avaliados com perguntas com
  gabarito e um conjunto de teste separado.
- **FastAPI** com autenticação por token, validações e uma tela web simples.
- **Embeddings locais** (sentence-transformers, modelo multilíngue), sem enviar documentos
  para fora só para indexar.
- **Provedores plugáveis**: Claude (padrão), OpenAI ou um provedor simulado para testes.
- Cuidados de segurança: resposta neutra quando não há contexto (não revela se a informação
  existe para outro perfil), nenhum token de acesso padrão no código e instrução para tratar o conteúdo dos documentos como dado,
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

copy .env.example .env        # preencha ANTHROPIC_API_KEY e troque os TOKENS
python -m scripts.ingerir_exemplos
uvicorn app.main:app --reload
```

Abra <http://localhost:8000> e entre com um dos tokens do `.env`
(`token-financeiro`, `token-tecnico` ou `token-admin`).
A documentação interativa da API fica em <http://localhost:8000/docs>.

**Sem chave de API?** Use `PROVEDOR_LLM=falso` no `.env`: a busca e as fontes funcionam de
verdade, e a resposta vem simulada, citando todos os trechos encontrados.

**Com um modelo local (Ollama), sem chave e sem custo:** instale o [Ollama](https://ollama.com),
rode `ollama pull qwen3:4b-instruct` e use no `.env`:

```
PROVEDOR_LLM=ollama
MODELO_LLM=qwen3:4b-instruct
```

Prefira um modelo sem raciocínio ("instruct"): o `qwen3:4b` comum raciocina antes de responder,
mesmo com o raciocínio desligado no pedido, e fica de 5 a 10 vezes mais lento. O texto desse
raciocínio, quando vaza na resposta, é descartado.

**Para usar a OpenAI:** instale com `pip install -e ".[openai]"`, defina `PROVEDOR_LLM=openai`,
preencha `OPENAI_API_KEY` e troque `MODELO_LLM` por um modelo da OpenAI.

### Com Docker

```bash
docker build -t assistente-documentos .
docker run --rm --env-file .env -v assistente-dados:/app/dados/indice \
    assistente-documentos python -m scripts.ingerir_exemplos
docker run --rm -p 8000:8000 --env-file .env -v assistente-dados:/app/dados/indice \
    assistente-documentos
```

A imagem tem cerca de 3,2 GB (PyTorch e o modelo de embeddings), e o primeiro build leva alguns
minutos. Depois disso, o container carrega o modelo sem internet. Para usar outro modelo de
embeddings, refaça o build com `--build-arg MODELO_EMBEDDINGS=...`, use o mesmo valor no `.env` e
ingira os documentos de novo.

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

As `fontes` trazem só os trechos citados na resposta, com o mesmo número usado no texto. Se o
modelo não citar nenhum (por exemplo, quando não encontra a informação), a lista vem vazia.

Erros mais comuns:

| Código | Quando |
|--------|--------|
| 401 / 403 | Token ausente ou inválido / rota só para admin |
| 409 | Já existe um documento com esse nome |
| 413 / 415 | Arquivo maior que 20 MB / formato não aceito |
| 422 | Dados inválidos, PDF ilegível, arquivo sem texto (ex.: PDF escaneado) ou fora de UTF-8 |
| 502 | O modelo devolveu uma resposta vazia, cortada ou recusada |

## Configuração

Tudo por variáveis de ambiente (veja `.env.example`):

| Variável              | Padrão | Descrição |
|-----------------------|--------|-----------|
| `PROVEDOR_LLM`        | `anthropic` | `anthropic`, `openai`, `ollama` ou `falso` |
| `OLLAMA_URL`          | `http://localhost:11434` | Endereço do Ollama, quando `PROVEDOR_LLM=ollama` |
| `MODELO_LLM`          | `claude-sonnet-5-6` | Modelo de linguagem |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | — | Chave do provedor escolhido |
| `PROVEDOR_EMBEDDINGS` | `local` | `local` ou `falso` |
| `MODELO_EMBEDDINGS`   | `paraphrase-multilingual-MiniLM-L12-v2` | Modelo do sentence-transformers |
| `NIVEL_LOG`           | `INFO` | `DEBUG`, `INFO`, `WARNING` ou `ERROR` |
| `PASTA_DADOS`         | `dados/indice` | Onde ficam o índice FAISS e os metadados |
| `PESO_LEXICAL`        | `0.3` | Peso do reforço por palavras em comum; `0` desliga |
| `PONTUACAO_MINIMA`    | `0.35` | Pontuação mínima (similaridade + reforço) para um trecho ir ao modelo |
| `TAMANHO_TRECHO` / `SOBREPOSICAO_TRECHO` | `800` / `150` | Divisão em trechos (caracteres). Depois de mudar, apague `PASTA_DADOS` e ingira de novo |
| `TOKENS`              | nenhum (obrigatório) | `token:perfil` separados por vírgula; sem eles a aplicação não sobe |

## Testes

```powershell
pytest
```

Os testes rodam offline, com embeddings e modelo simulados. Os mais importantes são os de
**isolamento de perfis**: para cada perfil, verificam que nenhum trecho de outro perfil aparece
nas fontes **nem no prompt** enviado ao modelo.

A cada push na `main` e a cada pull request, o GitHub Actions roda os testes e o lint em Python 3.11,
3.12 e 3.14 ([`testes.yml`](.github/workflows/testes.yml)).

## Logs

Cada pergunta e cada ingestão geram uma linha com perfil, quantidade de trechos, pontuação e tempo:

```
INFO app.rag: pergunta respondida: perfil=tecnico trechos=4 citados=4 melhor=0.81 busca=22ms modelo=0ms
```

O texto das perguntas, das respostas e dos documentos e os tokens **nunca vão para o log**, e há um
teste para isso. O nível é definido por `NIVEL_LOG`.

## Qualidade da busca

`python -m scripts.avaliar` mede a recuperação com perguntas com gabarito, sem precisar de chave de
API. São três conjuntos em [`dados/avaliacao/`](dados/avaliacao), cada um escrito antes da medição:

| Conjunto | Perguntas | Uso |
|----------|-----------|-----|
| `perguntas.json` | 34 | Comparar opções de busca |
| `validacao.json` | 30 | Escolher o corte de pontuação |
| `teste.json` | 30 | Só medir o resultado final |

Resultado no conjunto de **teste** (20 perguntas com resposta e 10 sem):

| Métrica | Versão inicial | Versão atual |
|---------|------|------|
| Trecho certo chega ao modelo | 70% (14 de 20) | **90% (18 de 20)** |
| Trecho certo em 1º lugar | 60% (12 de 20) | **70% (14 de 20)** |
| Trecho certo entre os 4 primeiros | 90% (18 de 20) | **95% (19 de 20)** |
| MRR | 0,71 | **0,82** |
| Perguntas sem resposta barradas antes do modelo | **70% (7 de 10)** | 60% (6 de 10) |

As duas versões foram medidas com os mesmos seis documentos. Antes de o PDF de exemplo entrar na base,
a versão inicial fazia 75% na primeira linha; a atual não mudou.

"Não barrada" **não é vazamento**: o modelo recebe só trechos do próprio perfil, que não contêm a
resposta, e é instruído a dizer que não encontrou.

O que mudou entre as versões:

1. **Markdown dividido por seção**, com o título repetido em cada trecho. Antes, um trecho misturava
   vários assuntos e a similaridade se diluía.
2. **Reforço lexical (BM25)** somado à similaridade, para termos exatos que os embeddings captam mal.
   Ele só reordena os trechos que o FAISS já liberou para o perfil.
3. **Corte de pontuação** de 0,30 para 0,35, porque a escala mudou com o reforço.

O que aprendi medindo:

- **A primeira tentativa falhou.** Com corte 0,40 (e ainda sem o PDF), o conjunto de ajuste subiu de 79% para 96%, mas o
  de validação caiu de 75% para 60%: o corte estava ajustado demais às perguntas conhecidas. Por
  isso existe um terceiro conjunto, que não participou de nenhuma escolha.
- **O ganho é real, mas modesto.** São 4 perguntas a mais em 20; a amostra é pequena e escrita pela
  mesma autoria do projeto.
- **Restam falhas de vocabulário**, como "Uber" para "aplicativos de transporte". O próximo passo
  provável é um modelo de embeddings mais forte.

## Escala

`python -m scripts.medir_escala` mede o tempo da busca com trechos sintéticos (sem contar o embedding
da pergunta e o modelo de linguagem). Mediana em um computador pessoal:

| Trechos | Perfil comum | Admin |
|---------|------|------|
| 10 mil | 5 ms | 6 ms |
| 100 mil | 10 ms | 15 ms |
| 200 mil | 16 ms | 26 ms |

Na versão inicial, 200 mil trechos levavam 100 ms (perfil comum) e 181 ms (admin). A medição mostrou
que a maior parte era remontar a lista de IDs permitidos a cada pergunta. Agora o filtro fica pronto em
memória, como um mapa de bits por perfil, e **é refeito sempre que o banco muda**, inclusive por outro
processo. Assim, uma permissão revogada vale já na busca seguinte, e há um teste para isso.

Limites conhecidos:

- A busca é exata e cresce junto com o número de trechos. Na casa dos milhões, o caminho é um índice
  aproximado (IVF ou HNSW), que troca um pouco de precisão por velocidade.
- O índice inteiro é regravado a cada documento ingerido: cerca de 0,4 s com 200 mil trechos.
- O índice fica na memória de um único processo. Para várias instâncias, seria preciso um banco
  vetorial compartilhado.

## Estrutura

```
app/
├── api/rotas.py          rotas da API
├── auth.py               token → perfil
├── busca/
│   ├── indice.py         FAISS com filtro por IDs
│   ├── lexical.py        reforço por palavras em comum (BM25)
│   ├── metadados.py      SQLite: documentos, perfis e trechos
│   └── buscador.py       ingestão e busca filtrada
├── ingestao/             leitura de PDF/MD/TXT e divisão em trechos
├── provedores/           Claude, OpenAI, embeddings locais e simulados
├── registro.py           configuração dos logs
├── rag.py                prompt, resposta e fontes
└── estatico/index.html   tela simples
dados/exemplos/           documentos fictícios por perfil
dados/avaliacao/          perguntas com gabarito
docs/demo.gif             demonstração
scripts/                  ingestão dos exemplos, avaliação e medição de tempo
tests/
```

## Limitações e próximos passos

- **Testado de ponta a ponta com um modelo real local** (`qwen3:4b-instruct` no Ollama, numa GTX
  1650 de 4 GB, com os embeddings locais): as perguntas de exemplo foram respondidas certo, em
  português e com a fonte certa (inclusive a página do PDF), em 4 a 17 segundos; perguntas sobre
  documentos de outro perfil, e uma tentativa de "ignore as regras", receberam a resposta neutra.
- **As integrações com Claude e OpenAI ainda não foram testadas com as APIs reais**, só com clientes
  simulados nos testes automáticos.
- Tokens fixos por perfil servem para demonstração; em produção, usar OAuth/JWT.
- Um documento pertence a perfis inteiros; permissões por usuário ou por seção ficam para depois.
- PDFs escaneados são recusados: não há OCR.
- Embeddings: só o provedor local está implementado; outro entra pela interface `ProvedorEmbeddings`.
- Não há remoção nem atualização de documentos ainda.
- A avaliação cobre só a busca; a qualidade do texto gerado pelo modelo ainda não é medida.
- Testar um modelo de embeddings mais forte e ampliar o conjunto de perguntas.
- O reforço lexical só reordena os 50 trechos mais similares; não busca fora deles.

## Licença

[MIT](LICENSE).
