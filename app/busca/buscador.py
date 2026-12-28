"""Une embeddings, índice FAISS e metadados: ingere documentos e busca respeitando o perfil."""

import threading
from dataclasses import dataclass, replace
from pathlib import Path

from app.busca import lexical
from app.busca.indice import IndiceVetorial
from app.busca.metadados import RepositorioMetadados, TrechoArmazenado
from app.ingestao.carregadores import DocumentoInvalido, carregar
from app.ingestao.divisor import dividir_paginas
from app.provedores.base import ProvedorEmbeddings

ARQUIVO_INDICE = "indice.faiss"
ARQUIVO_METADADOS = "metadados.db"

# Quantos trechos o FAISS devolve para serem reordenados com o reforço lexical
CANDIDATOS = 50


@dataclass(frozen=True)
class Resultado:
    trecho: TrechoArmazenado
    pontuacao: float  # cosseno + peso_lexical * BM25 (este entre 0 e 1)


class Buscador:
    def __init__(
        self,
        embeddings: ProvedorEmbeddings,
        metadados: RepositorioMetadados,
        indice: IndiceVetorial | None = None,
        tamanho_trecho: int = 800,
        sobreposicao_trecho: int = 150,
        pasta: Path | None = None,
        peso_lexical: float = 0.3,
    ):
        self.embeddings = embeddings
        self.metadados = metadados
        self.indice = indice or IndiceVetorial(embeddings.dimensao)
        if self.indice.dimensao != embeddings.dimensao:
            raise ValueError(
                f"o índice salvo tem dimensão {self.indice.dimensao}, mas o modelo de embeddings "
                f"gera {embeddings.dimensao}. Apague a pasta de dados e ingira de novo."
            )
        self.tamanho_trecho = tamanho_trecho
        self.sobreposicao_trecho = sobreposicao_trecho
        self.pasta = pasta
        self.peso_lexical = peso_lexical
        self._trava = threading.Lock()

    @classmethod
    def abrir(cls, embeddings: ProvedorEmbeddings, pasta: Path, **kwargs) -> "Buscador":
        """Abre (ou cria) um buscador persistido em disco."""
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        caminho_indice = pasta / ARQUIVO_INDICE
        indice = IndiceVetorial.carregar(caminho_indice) if caminho_indice.exists() else None
        metadados = RepositorioMetadados(pasta / ARQUIVO_METADADOS)
        return cls(embeddings, metadados, indice, pasta=pasta, **kwargs)

    def ingerir_arquivo(
        self, caminho: str | Path, perfis: list[str], nome: str | None = None
    ) -> int:
        """Lê, divide, gera embeddings e indexa. Devolve a quantidade de trechos."""
        paginas = carregar(caminho)
        if nome:
            paginas = [replace(p, documento=nome) for p in paginas]
        trechos = dividir_paginas(paginas, self.tamanho_trecho, self.sobreposicao_trecho)
        if not trechos:
            # Sem isto, o nome ficaria ocupado por um documento que nunca aparece nas buscas.
            raise DocumentoInvalido("o documento não tem texto (pode ser um PDF escaneado)")
        nome_final = nome or Path(caminho).name
        vetores = self.embeddings.gerar([t.texto for t in trechos])
        with self._trava:
            ids = self.metadados.adicionar_documento(nome_final, perfis, trechos)
            self.indice.adicionar(ids, vetores)
            if self.pasta is not None:
                self.indice.salvar(self.pasta / ARQUIVO_INDICE)
        return len(ids)

    def buscar(self, pergunta: str, perfil: str, k: int = 4) -> list[Resultado]:
        ids_permitidos = self.metadados.ids_permitidos(perfil)
        if not ids_permitidos:
            return []
        vetor = self.embeddings.gerar([pergunta])[0]
        with self._trava:
            encontrados = self.indice.buscar(vetor, max(k, CANDIDATOS), ids_permitidos)
        trechos = self.metadados.obter_trechos([i for i, _ in encontrados])
        candidatos = [(trechos[i], cosseno) for i, cosseno in encontrados if i in trechos]
        reforcos = lexical.pontuar(pergunta, [t.texto for t, _ in candidatos])
        resultados = [
            Resultado(trecho, cosseno + self.peso_lexical * reforco)
            for (trecho, cosseno), reforco in zip(candidatos, reforcos)
        ]
        return sorted(resultados, key=lambda r: r.pontuacao, reverse=True)[:k]
