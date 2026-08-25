"""Jogos — o calendário público.

Lista os jogos de um campeonato por data, mostrando placar e situação
(agendado, aguardando confirmação, confirmado). É a tela onde qualquer
sócio acompanha a rodada sem precisar de login.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st
from sqlalchemy import select

from bocha.db.models import Equipe
from bocha.db.session import sessao
from bocha.domain import StatusJogo
from bocha.services import campeonatos as C, jogos as J

st.title("📅 Jogos")

_SIT = {
    StatusJogo.AGENDADO.value: "🕗 Agendado",
    StatusJogo.AGUARDANDO.value: "⏳ Aguardando confirmação",
    StatusJogo.CONFIRMADO.value: "✅ Confirmado",
}

with sessao() as s:
    anos = C.anos_disponiveis(s)
    if not anos:
        st.info("Nenhum campeonato cadastrado ainda.")
        st.stop()

    ano_padrao = date.today().year if date.today().year in anos else anos[0]
    ano = st.selectbox("Ano", anos, index=anos.index(ano_padrao))
    camps = C.listar_campeonatos(s, ano=ano)
    camp_id = st.selectbox(
        "Campeonato", [c.id for c in camps],
        format_func=lambda i: next(c.nome for c in camps if c.id == i),
    )

    jogos = J.listar_jogos(s, campeonato_id=camp_id)
    if not jogos:
        st.info("Nenhum jogo agendado para este campeonato.")
        st.stop()

    # nomes das equipes num mapa só, para não consultar dentro do laço
    nomes = {e.id: e.nome for e in s.scalars(
        select(Equipe).where(Equipe.campeonato_id == camp_id)
    )}

    linhas = []
    for j in jogos:
        r = J.resultado_do_jogo(j)
        if r is None:
            placar = "—"
        else:
            placar = f"{r.partidas_casa} x {r.partidas_visitante}  ({r.pontos_casa}-{r.pontos_visitante} pts)"
        linhas.append({
            "Data": j.data.strftime("%d/%m") if j.data else "—",
            "Hora": j.hora.strftime("%H:%M") if j.hora else "—",
            "Casa": nomes.get(j.equipe_casa_id, "?"),
            "Placar": placar,
            "Visitante": nomes.get(j.equipe_visitante_id, "?"),
            "Situação": _SIT.get(j.status, j.status),
        })

    st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
