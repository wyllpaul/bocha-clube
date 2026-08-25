"""
Conexão com o banco — o único ponto por onde tudo passa.

Todas as telas e comandos usam `sessao()`, então o tratamento de conexão
mora aqui e vale para o sistema inteiro. Não há retry espalhado por página.

O problema concreto (herdado da experiência do projeto de corridas): o Neon
**hiberna** após alguns minutos sem uso. A conexão guardada no pool morre, e
o primeiro acesso depois da pausa estourava na cara do usuário. São três
defesas, em camadas:

  1. `pool_pre_ping` — antes de entregar uma conexão do pool, o SQLAlchemy a
     testa; se estiver morta, descarta e abre outra. Resolve sozinho o caso
     mais comum, sem código nosso.
  2. `pool_recycle` — descarta conexões ociosas antes que o servidor as
     derrube, evitando o teste acima na maioria das vezes.
  3. `esperar_banco()` — quando o banco está de fato dormindo, acordar leva
     alguns segundos. Tentamos algumas vezes, com espera crescente, em vez
     de falhar na primeira.
"""

from __future__ import annotations

import time
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from ..config import DATABASE_URL
from .models import Base

_eh_sqlite = DATABASE_URL.startswith("sqlite")

if _eh_sqlite:
    _opcoes = {"connect_args": {"check_same_thread": False}}
else:
    _opcoes = {
        # testa a conexão antes de usar: é isto que absorve a hibernação
        "pool_pre_ping": True,
        # descarta conexões ociosas antes que o servidor as encerre
        "pool_recycle": 280,
        # o pool gratuito do Neon é pequeno; não vale segurar conexão à toa
        "pool_size": 3,
        "max_overflow": 2,
        # acordar o banco leva alguns segundos — não desistir cedo demais
        "connect_args": {"connect_timeout": 20},
    }

_engine = create_engine(DATABASE_URL, echo=False, future=True, **_opcoes)
SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False, class_=Session)


def esperar_banco(tentativas: int = 4, espera_inicial: float = 1.0) -> None:
    """
    Garante que o banco responde, dando tempo para ele acordar.

    Só faz sentido para banco remoto: SQLite não hiberna. A espera cresce a
    cada tentativa (1s, 2s, 4s...) porque o Neon costuma levar poucos
    segundos, e insistir rápido demais só desperdiça tentativa.

    Levanta a última OperationalError se não conseguir — quem chama decide
    como mostrar isso.
    """
    if _eh_sqlite:
        return

    espera = espera_inicial
    ultimo: Exception | None = None
    for tentativa in range(1, tentativas + 1):
        try:
            with _engine.connect() as con:
                con.execute(text("SELECT 1"))
            return
        except OperationalError as e:
            ultimo = e
            if tentativa == tentativas:
                break
            time.sleep(espera)
            espera *= 2
    if ultimo is not None:
        raise ultimo


def criar_schema() -> None:
    esperar_banco()
    Base.metadata.create_all(_engine)


def engine():
    return _engine


@contextmanager
def sessao():
    """
    Escopo transacional: commita no fim, faz rollback se estourar.

    Sempre usar como `with sessao() as s:`. Ninguém abre SessionLocal na mão
    — assim o commit/rollback é garantido num lugar só.
    """
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
