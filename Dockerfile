FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/modelos

WORKDIR /app

# PyTorch só para CPU (bem menor que a versão com CUDA)
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY pyproject.toml README.md LICENSE ./
COPY app ./app
COPY scripts ./scripts
COPY dados/exemplos ./dados/exemplos
RUN pip install ".[anthropic,local]"

# Baixa o modelo de embeddings durante o build, para o container subir sem internet
ARG MODELO_EMBEDDINGS=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${MODELO_EMBEDDINGS}')"

RUN useradd --create-home --uid 1000 app && mkdir -p /app/dados/indice && chown -R app /app/dados
USER app

ENV PASTA_DADOS=/app/dados/indice
VOLUME ["/app/dados/indice"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/saude')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
