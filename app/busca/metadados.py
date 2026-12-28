"""Repositório de metadados em SQLite: documentos, perfis permitidos e trechos.

O ID de cada trecho é o mesmo usado no índice FAISS.
"""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.ingestao.divisor import Trecho

PERFIL_ADMIN = "admin"

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS documentos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT NOT NULL UNIQUE,
    ingerido_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documento_perfis (
    documento_id INTEGER NOT NULL REFERENCES documentos(id) ON DELETE CASCADE,
    perfil       TEXT NOT NULL,
    PRIMARY KEY (documento_id, perfil)
);
CREATE TABLE IF NOT EXISTS trechos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    documento_id INTEGER NOT NULL REFERENCES documentos(id) ON DELETE CASCADE,
    pagina       INTEGER,
    ordem        INTEGER NOT NULL,
    texto        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_perfis_perfil ON documento_perfis(perfil);
CREATE INDEX IF NOT EXISTS idx_trechos_documento ON trechos(documento_id);
"""


@dataclass(frozen=True)
class TrechoArmazenado:
    id: int
    documento: str
    pagina: int | None
    texto: str


@dataclass(frozen=True)
class DocumentoInfo:
    nome: str
    perfis: list[str]
    trechos: int
    ingerido_em: str


class DocumentoDuplicado(ValueError):
    pass


class RepositorioMetadados:
    def __init__(self, caminho: str | Path = ":memory:"):
        if caminho != ":memory:":
            Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self._conexao = sqlite3.connect(str(caminho), check_same_thread=False)
        self._conexao.execute("PRAGMA foreign_keys = ON")
        self._conexao.executescript(_ESQUEMA)

    def fechar(self) -> None:
        self._conexao.close()

    # --- escrita ------------------------------------------------------------------

    def adicionar_documento(self, nome: str, perfis: list[str], trechos: list[Trecho]) -> list[int]:
        """Grava o documento e seus trechos; devolve os IDs dos trechos, na mesma ordem."""
        perfis = sorted({p.strip().lower() for p in perfis if p.strip()})
        if not perfis:
            raise ValueError("o documento precisa de pelo menos um perfil")
        with self._conexao:
            try:
                cursor = self._conexao.execute(
                    "INSERT INTO documentos (nome, ingerido_em) VALUES (?, ?)",
                    (nome, datetime.now(UTC).isoformat(timespec="seconds")),
                )
            except sqlite3.IntegrityError as erro:
                raise DocumentoDuplicado(f"documento já existe: {nome}") from erro
            documento_id = cursor.lastrowid
            self._conexao.executemany(
                "INSERT INTO documento_perfis (documento_id, perfil) VALUES (?, ?)",
                [(documento_id, p) for p in perfis],
            )
            ids = []
            for trecho in trechos:
                cursor = self._conexao.execute(
                    "INSERT INTO trechos (documento_id, pagina, ordem, texto) VALUES (?, ?, ?, ?)",
                    (documento_id, trecho.pagina, trecho.ordem, trecho.texto),
                )
                ids.append(cursor.lastrowid)
        return ids

    # --- leitura ------------------------------------------------------------------

    def versao(self) -> tuple[int, int]:
        """Muda sempre que o banco muda, por esta conexão ou por outro processo.

        Permite reaproveitar o filtro de permissões sem o risco de usar um desatualizado.
        """
        (de_fora,) = self._conexao.execute("PRAGMA data_version").fetchone()
        return de_fora, self._conexao.total_changes

    def ids_permitidos(self, perfil: str) -> list[int]:
        """IDs dos trechos que o perfil pode ver. Admin vê todos."""
        perfil = perfil.strip().lower()
        if perfil == PERFIL_ADMIN:
            linhas = self._conexao.execute("SELECT id FROM trechos")
        else:
            linhas = self._conexao.execute(
                """
                SELECT t.id FROM trechos t
                JOIN documento_perfis dp ON dp.documento_id = t.documento_id
                WHERE dp.perfil = ?
                """,
                (perfil,),
            )
        return [linha[0] for linha in linhas]

    def obter_trechos(self, ids: list[int]) -> dict[int, TrechoArmazenado]:
        if not ids:
            return {}
        marcadores = ",".join("?" * len(ids))
        linhas = self._conexao.execute(
            f"""
            SELECT t.id, d.nome, t.pagina, t.texto FROM trechos t
            JOIN documentos d ON d.id = t.documento_id
            WHERE t.id IN ({marcadores})
            """,
            [int(i) for i in ids],
        )
        return {linha[0]: TrechoArmazenado(*linha) for linha in linhas}

    def listar_documentos(self, perfil: str) -> list[DocumentoInfo]:
        perfil = perfil.strip().lower()
        filtro = (
            ""
            if perfil == PERFIL_ADMIN
            else ("WHERE d.id IN (SELECT documento_id FROM documento_perfis WHERE perfil = ?)")
        )
        parametros = () if perfil == PERFIL_ADMIN else (perfil,)
        linhas = self._conexao.execute(
            f"""
            SELECT d.nome, d.ingerido_em,
                   (SELECT group_concat(perfil, ',') FROM
                        (SELECT perfil FROM documento_perfis
                         WHERE documento_id = d.id ORDER BY perfil)),
                   (SELECT count(*) FROM trechos WHERE documento_id = d.id)
            FROM documentos d {filtro}
            ORDER BY d.nome
            """,
            parametros,
        )
        return [
            DocumentoInfo(nome=nome, perfis=perfis.split(","), trechos=qtd, ingerido_em=quando)
            for nome, quando, perfis, qtd in linhas
        ]
