"""Une embeddings, índice FAISS e metadados: ingere documentos e busca respeitando o perfil."""

from dataclasses import dataclass, replace
from pathlib import Path

from app.busca.indice import IndiceVetorial
from app.busca.metadados import RepositorioMetadados, TrechoArmazenado
from app.ingestao.carregadores import carregar
from app.ingestao.divisor import dividir_paginas
from app.provedores.base import ProvedorEmbeddings


@dataclass(frozen=True)
class Resultado:
    trecho: TrechoArmazenado
    pontuacao: float


class Buscador:
    def __init__(
        self,
        embeddings: ProvedorEmbeddings,
        metadados: RepositorioMetadados,
        indice: IndiceVetorial | None = None,
        tamanho_trecho: int = 800,
        sobreposicao_trecho: int = 150,
    ):
        self.embeddings = embeddings
        self.metadados = metadados
        self.indice = indice or IndiceVetorial(embeddings.dimensao)
        self.tamanho_trecho = tamanho_trecho
        self.sobreposicao_trecho = sobreposicao_trecho

    def ingerir_arquivo(self, caminho: str | Path, perfis: list[str], nome: str | None = None) -> int:
        """Lê, divide, gera embeddings e indexa. Devolve a quantidade de trechos."""
        paginas = carregar(caminho)
        if nome:
            paginas = [replace(p, documento=nome) for p in paginas]
        trechos = dividir_paginas(paginas, self.tamanho_trecho, self.sobreposicao_trecho)
        nome_final = nome or Path(caminho).name
        vetores = self.embeddings.gerar([t.texto for t in trechos])
        ids = self.metadados.adicionar_documento(nome_final, perfis, trechos)
        self.indice.adicionar(ids, vetores)
        return len(ids)

    def buscar(self, pergunta: str, perfil: str, k: int = 4) -> list[Resultado]:
        ids_permitidos = self.metadados.ids_permitidos(perfil)
        if not ids_permitidos:
            return []
        vetor = self.embeddings.gerar([pergunta])[0]
        encontrados = self.indice.buscar(vetor, k, ids_permitidos)
        trechos = self.metadados.obter_trechos([i for i, _ in encontrados])
        return [Resultado(trechos[i], p) for i, p in encontrados if i in trechos]
