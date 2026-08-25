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


# roda uma vez por processo: não vale refazer o create_all a cada rerun do
# Streamlit (a UI chama preparar_banco em toda interação).
_schema_pronto = False

# número arbitrário e fixo, só para identificar ESTE lock entre processos.
_LOCK_SCHEMA = 918273


def criar_schema() -> None:
    """
    Cria as tabelas que faltam — de forma segura sob concorrência.

    O create_all faz "checa se existe -> cria se não". Esse passo NÃO é
    atômico: o Streamlit reexecuta o script a cada clique e o Neon fica atrás
    de um pooler, então em um banco novo dois processos podem checar "não
    existe" ao mesmo tempo, os dois tentam criar, e um bate no índice único
    do catálogo (pg_class_relname_nsp_index -> UniqueViolation).

    Duas defesas:
      1. Um advisory lock do Postgres serializa a criação: só um processo
         cria por vez; os demais esperam e então enxergam as tabelas já
         prontas (o create_all vira no-op).
      2. Se a corrida JÁ tiver acontecido (tabela criada por outro entre o
         nosso checa e o cria), tratamos o "já existe" como sucesso — o
         objetivo (schema existir) foi atingido.
    """
    global _schema_pronto
    if _schema_pronto:
        return

    esperar_banco()

    if _eh_sqlite:
        # SQLite é arquivo local, sem pooler nem concorrência de processos:
        # não há corrida a proteger.
        Base.metadata.create_all(_engine)
        _schema_pronto = True
        return

    from sqlalchemy.exc import IntegrityError, ProgrammingError

    try:
        # um begin() = uma transação; o lock de transação (pg_advisory_xact_lock)
        # é liberado sozinho no commit, mesmo se algo falhar.
        with _engine.begin() as con:
            con.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_SCHEMA})
            # usar a MESMA conexão do lock, para o checkfirst rodar sob ele
            Base.metadata.create_all(con)
    except (IntegrityError, ProgrammingError) as e:
        # corrida remanescente ("relation already exists" / UniqueViolation no
        # pg_class): outro processo já criou. Isso é o resultado desejado.
        msg = str(e).lower()
        benigno = "already exists" in msg or "pg_class_relname_nsp_index" in msg
        if not benigno:
            raise

    _schema_pronto = True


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
