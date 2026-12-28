"""Ingere os documentos fictícios de dados/exemplos.

Cada subpasta define os perfis que podem ver os arquivos dentro dela:
  financeiro/ → financeiro
  tecnico/    → tecnico
  geral/      → financeiro e tecnico

Uso:  python -m scripts.ingerir_exemplos
"""

from pathlib import Path

from app.busca.buscador import Buscador
from app.busca.metadados import DocumentoDuplicado
from app.config import obter_configuracoes
from app.ingestao.carregadores import EXTENSOES_SUPORTADAS
from app.provedores.fabrica import criar_embeddings

PASTA_EXEMPLOS = Path(__file__).resolve().parent.parent / "dados" / "exemplos"

PERFIS_POR_PASTA = {
    "financeiro": ["financeiro"],
    "tecnico": ["tecnico"],
    "geral": ["financeiro", "tecnico"],
}


def ingerir_exemplos(buscador: Buscador, pasta: Path = PASTA_EXEMPLOS) -> dict[str, int]:
    """Devolve {nome do documento: trechos}. Documentos já ingeridos são pulados."""
    ingeridos: dict[str, int] = {}
    for subpasta, perfis in PERFIS_POR_PASTA.items():
        for arquivo in sorted((pasta / subpasta).glob("*")):
            if arquivo.suffix.lower() not in EXTENSOES_SUPORTADAS:
                continue
            try:
                ingeridos[arquivo.name] = buscador.ingerir_arquivo(arquivo, perfis)
            except DocumentoDuplicado:
                print(f"  já existia, pulado: {arquivo.name}")
                continue
            print(f"  {arquivo.name}: {ingeridos[arquivo.name]} trechos → {', '.join(perfis)}")
    return ingeridos


def main() -> None:
    config = obter_configuracoes()
    print(f"Carregando embeddings ({config.provedor_embeddings})…")
    buscador = Buscador.abrir(
        criar_embeddings(config),
        config.pasta_dados,
        tamanho_trecho=config.tamanho_trecho,
        sobreposicao_trecho=config.sobreposicao_trecho,
    )
    print(f"Ingerindo documentos de exemplo em {config.pasta_dados}…")
    ingeridos = ingerir_exemplos(buscador)
    print(f"Pronto: {len(ingeridos)} documentos novos.")


if __name__ == "__main__":
    main()
