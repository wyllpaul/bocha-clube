"""
Classificação — monta a tabela igual à da planilha do clube.

Regra que não se dobra: a classificação lê SÓ jogos CONFIRMADOS. Placar que
um atleta informou e ninguém confirmou ainda não conta — é isso que impede
alguém de subir na tabela por conta própria. O cálculo em si (PTS, 2x0, SAL+
etc.) é do domínio; aqui só buscamos os jogos e alimentamos o acumulador.

Devolve um DataFrame porque a UI é Streamlit + pandas, mas repare que o
CÁLCULO não está no pandas: está em domain.LinhaClassificacao. Se um dia a
UI mudar, o cálculo continua íntegro e testado.
"""

from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db.models import Equipe, Jogo
from ..domain import (
    LinhaClassificacao, PlacarPartida, StatusJogo, consolidar,
    ordenar_classificacao,
)


def _linhas_do_grupo(s: Session, campeonato_id: int, grupo_id: int) -> list[LinhaClassificacao]:
    """
    Acumula a classificação de um grupo, jogo confirmado por jogo confirmado.

    Só jogos de fase 'grupo' e status 'confirmado' entram — mata/final não
    mexe na tabela de pontos do grupo, e placar não confirmado não conta.
    """
    equipes = list(
        s.scalars(select(Equipe).where(Equipe.grupo_id == grupo_id))
    )
    linhas: dict[int, LinhaClassificacao] = {
        e.id: LinhaClassificacao(equipe_id=e.id) for e in equipes
    }

    jogos = list(
        s.scalars(
            select(Jogo)
            .options(selectinload(Jogo.partidas))
            .where(
                Jogo.campeonato_id == campeonato_id,
                Jogo.grupo_id == grupo_id,
                Jogo.fase == "grupo",
                Jogo.status == StatusJogo.CONFIRMADO.value,
            )
        )
    )
    for j in jogos:
        if not j.partidas:
            continue
        r = consolidar([PlacarPartida(p.pontos_casa, p.pontos_visitante) for p in j.partidas])
        if j.equipe_casa_id in linhas:
            linhas[j.equipe_casa_id].adicionar_jogo(r, sou_casa=True)
        if j.equipe_visitante_id in linhas:
            linhas[j.equipe_visitante_id].adicionar_jogo(r, sou_casa=False)

    return ordenar_classificacao(list(linhas.values()))


def tabela_do_grupo(s: Session, campeonato_id: int, grupo_id: int) -> pd.DataFrame:
    """
    A tabela de um grupo, com as MESMAS colunas da planilha do clube.

    Colunas: Pos, Equipe, JOG, PTS, 2x0, 1x1, 0x2, SAL+, SAL-, TOTAL.
    """
    linhas = _linhas_do_grupo(s, campeonato_id, grupo_id)
    nomes = {
        e.id: e.nome
        for e in s.scalars(select(Equipe).where(Equipe.grupo_id == grupo_id))
    }
    registros = []
    for pos, l in enumerate(linhas, start=1):
        registros.append({
            "Pos": pos,
            "Equipe": nomes.get(l.equipe_id, f"#{l.equipe_id}"),
            "JOG": l.jogos,
            "PTS": l.pontos,
            "2x0": l.vitorias_2x0,
            "1x1": l.empates_1x1,
            "0x2": l.derrotas_0x2,
            "SAL+": l.saldo_pro,
            "SAL-": l.saldo_contra,
            "TOTAL": l.total,
        })
    return pd.DataFrame(
        registros,
        columns=["Pos", "Equipe", "JOG", "PTS", "2x0", "1x1", "0x2", "SAL+", "SAL-", "TOTAL"],
    )
