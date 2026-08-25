#!/usr/bin/env python3
"""
CLI de administração.

    python scripts/cli.py init
    python scripts/cli.py criar-admin --login admin --senha SUA_SENHA
    python scripts/cli.py seed-exemplo
    python scripts/cli.py campeonatos
    python scripts/cli.py atletas

O objetivo é ter, fora do Streamlit, as operações de bootstrap (criar o
schema e o primeiro admin) e alguns relatórios rápidos. Tudo o mais é pela
tela de Administração.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bocha.config import LOGIN_ADMIN_INICIAL, SENHA_ADMIN_INICIAL
from bocha.db.session import criar_schema, sessao
from bocha.services import auth, campeonatos as C


def cmd_init(_):
    criar_schema()
    print("Schema criado.")


def cmd_criar_admin(a):
    criar_schema()
    login = a.login or LOGIN_ADMIN_INICIAL
    senha = a.senha or SENHA_ADMIN_INICIAL
    if not senha:
        print("Erro: informe --senha (ou defina BOCHA_SENHA_ADMIN).")
        sys.exit(1)
    with sessao() as s:
        u = auth.garantir_admin_inicial(s, login, senha)
        if u is None:
            print("Já existe um administrador — nada a fazer.")
        else:
            print(f"Administrador '{login}' criado.")


def cmd_seed_exemplo(_):
    from seed_exemplo import semear  # import tardio: só quando pedido

    criar_schema()
    with sessao() as s:
        resumo = semear(s)
    print(resumo)


def cmd_campeonatos(_):
    criar_schema()
    with sessao() as s:
        for c in C.listar_campeonatos(s):
            grupos = ", ".join(g.nome for g in C.grupos_do_campeonato(s, c.id)) or "-"
            print(f"[{c.id}] {c.nome} ({c.ano}) · grupos: {grupos}")


def cmd_atletas(_):
    criar_schema()
    with sessao() as s:
        for a in C.listar_atletas(s):
            print(f"[{a.id}] {a.nome} ({a.sexo})" + (f" ~{a.apelido}" if a.apelido else ""))


def main():
    p = argparse.ArgumentParser(description="Administração do painel de bocha")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init").set_defaults(fn=cmd_init)

    pa = sub.add_parser("criar-admin", help="cria o primeiro administrador")
    pa.add_argument("--login", default=None)
    pa.add_argument("--senha", default=None)
    pa.set_defaults(fn=cmd_criar_admin)

    sub.add_parser("seed-exemplo", help="popula dados de exemplo").set_defaults(fn=cmd_seed_exemplo)
    sub.add_parser("campeonatos").set_defaults(fn=cmd_campeonatos)
    sub.add_parser("atletas").set_defaults(fn=cmd_atletas)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    # o seed vive em scripts/, ao lado deste arquivo
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
