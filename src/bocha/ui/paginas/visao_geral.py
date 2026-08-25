"""Classificação — a tela principal, pública.

Escolhe um campeonato e mostra a tabela de cada grupo, com as mesmas
colunas da planilha do clube (JOG, PTS, 2x0, 1x1, 0x2, SAL+, SAL-, TOTAL).
Só desenha: os números vêm de services/classificacao.py.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from bocha.db.session import sessao
from bocha.services import campeonatos as C, classificacao as K

st.title("🏆 Classificação")

with sessao() as s:
    anos = C.anos_disponiveis(s)
    if not anos:
        st.info(
            "Nenhum campeonato cadastrado ainda. O funcionário cria os "
            "campeonatos na área de **Administração**."
        )
        st.stop()

    ano_padrao = date.today().year if date.today().year in anos else anos[0]
    col1, col2 = st.columns([1, 3])
    with col1:
        ano = st.selectbox("Ano", anos, index=anos.index(ano_padrao))

    camps = C.listar_campeonatos(s, ano=ano)
    if not camps:
        st.info("Nenhum campeonato neste ano.")
        st.stop()

    with col2:
        nomes = {c.id: c.nome + (" (encerrado)" if c.encerrado else "") for c in camps}
        camp_id = st.selectbox(
            "Campeonato", list(nomes), format_func=lambda i: nomes[i]
        )

    grupos = C.grupos_do_campeonato(s, camp_id)
    if not grupos:
        st.warning("Este campeonato ainda não tem grupos.")
        st.stop()

    st.caption(
        "A classificação conta apenas jogos **confirmados**. Placar informado "
        "por um atleta e ainda não confirmado pelo adversário não entra."
    )

    for g in grupos:
        st.subheader(f"Grupo {g.nome}")
        df = K.tabela_do_grupo(s, camp_id, g.id)
        if df.empty:
            st.caption("Sem equipes neste grupo.")
            continue
        st.dataframe(
            df,
            hide_index=True,
            width="stretch",
            column_config={
                "Pos": st.column_config.NumberColumn("Pos", width="small"),
                "PTS": st.column_config.NumberColumn("PTS", help="Pontos: 2 por vitória (2x0), 1 por empate (1x1)"),
                "SAL+": st.column_config.NumberColumn("SAL+", help="Pontos pró (soma das partidas)"),
                "SAL-": st.column_config.NumberColumn("SAL-", help="Pontos contra"),
                "TOTAL": st.column_config.NumberColumn("TOTAL", help="Saldo = SAL+ menos SAL- (desempate)"),
            },
        )
