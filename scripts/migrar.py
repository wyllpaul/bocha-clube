#!/usr/bin/env python3
"""
Migração leve de schema (o projeto ainda não usa Alembic — ver docs/06).

Acrescenta colunas novas em bancos já existentes. É idempotente: rodar
várias vezes não faz mal. Funciona em SQLite e Postgres.

    python scripts/migrar.py

Enquanto o banco tem poucos dados, costuma ser mais limpo apagar e recriar
(`init`) do que migrar. Este script existe para quando já houver dado real
que você não quer perder.

Como usar quando um modelo ganhar coluna nova: adicione a entrada em NOVAS
(tabela -> coluna -> DDL) e rode. O DDL vai direto no ALTER TABLE, então
use tipos que SQLite e Postgres entendam igual (INTEGER, VARCHAR(n),
BOOLEAN, TIMESTAMP...).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sqlalchemy import inspect, text

from bocha.db.session import criar_schema, engine

# tabela -> coluna -> DDL. Vazio por enquanto: o schema inicial já tem tudo.
# Exemplo de uso futuro:
#   NOVAS = {"atleta": {"data_nascimento": "DATE"}}
NOVAS: dict[str, dict[str, str]] = {}


def migrar() -> None:
    criar_schema()  # cria tabelas que ainda não existem
    eng = engine()
    insp = inspect(eng)
    aplicadas = 0
    with eng.begin() as con:
        for tabela, colunas in NOVAS.items():
            if tabela not in insp.get_table_names():
                continue
            existentes = {c["name"] for c in insp.get_columns(tabela)}
            for coluna, ddl in colunas.items():
                if coluna in existentes:
                    continue
                con.execute(text(f'ALTER TABLE {tabela} ADD COLUMN {coluna} {ddl}'))
                print(f"+ {tabela}.{coluna}")
                aplicadas += 1
    print(f"Migração concluída ({aplicadas} coluna(s) adicionada(s)).")


if __name__ == "__main__":
    migrar()
