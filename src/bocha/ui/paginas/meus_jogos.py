"""Meus Jogos — a tela que tira o trabalho do funcionário.

Aqui o atleta logado vê só os jogos em que joga e pode:
  * informar o placar de um jogo ainda sem resultado (ou corrigir o que ele
    mesmo lançou) — que fica AGUARDANDO confirmação do adversário;
  * confirmar um placar que o adversário lançou contra ele.

A permissão é decidida em services/jogos.py (usuario_pode_informar /
confirmar_placar); esta tela só desenha o formulário e mostra o erro que o
serviço devolver.
"""

from __future__ import annotations

import streamlit as st
from sqlalchemy import select

from _comum import exigir_login
from bocha.db.models import Equipe, Usuario
from bocha.db.session import sessao
from bocha.domain import StatusJogo
from bocha.services import jogos as J
from bocha.services.campeonatos import ErroRegra

u = exigir_login()
if u.atleta_id is None:
    st.title("🎽 Meus Jogos")
    st.info("Seu login não está vinculado a um atleta. Fale com o funcionário do clube.")
    st.stop()

st.title("🎽 Meus Jogos")
st.caption(
    "Informe o placar dos seus jogos. Quando você lança, o resultado fica "
    "**aguardando** até o adversário (ou o funcionário) confirmar."
)

with sessao() as s:
    meus = J.jogos_do_atleta(s, u.atleta_id)
    if not meus:
        st.info("Você ainda não tem jogos agendados.")
        st.stop()

    nomes = {e.id: e.nome for e in s.scalars(select(Equipe))}
    # recarrega o usuário nesta sessão para passar aos serviços
    usuario = s.get(Usuario, u.id)

    for j in meus:
        casa = nomes.get(j.equipe_casa_id, "?")
        visitante = nomes.get(j.equipe_visitante_id, "?")
        data_txt = j.data.strftime("%d/%m") if j.data else "sem data"

        with st.container(border=True):
            st.markdown(f"**{casa}**  ×  **{visitante}**  · {data_txt}")

            r = J.resultado_do_jogo(j)
            if r is not None:
                st.write(
                    f"Placar atual: **{r.partidas_casa} x {r.partidas_visitante}** "
                    f"(partidas) — {r.pontos_casa} a {r.pontos_visitante} pontos."
                )

            # ------- confirmar placar que o adversário lançou -------
            if j.status == StatusJogo.AGUARDANDO.value and j.informado_por_id != u.id:
                st.warning("Aguardando sua confirmação.")
                if st.button("Confirmar este placar", key=f"conf_{j.id}", type="primary"):
                    try:
                        J.confirmar_placar(s, j.id, usuario)
                        st.success("Placar confirmado!")
                        st.rerun()
                    except ErroRegra as e:
                        st.error(str(e))

            elif j.status == StatusJogo.AGUARDANDO.value:
                st.info("Você lançou este placar. Aguardando o adversário confirmar.")

            elif j.status == StatusJogo.CONFIRMADO.value:
                st.success("Confirmado — já conta na classificação.")

            # ------- informar / corrigir placar -------
            pode_editar = j.status != StatusJogo.CONFIRMADO.value or True
            rotulo = "Corrigir placar" if r is not None else "Informar placar"
            with st.expander(rotulo):
                st.caption("Duas partidas, cada uma até 12 pontos.")
                c1, c2 = st.columns(2)
                p1c = c1.number_input(f"Partida 1 — {casa}", 0, 30, key=f"p1c_{j.id}", value=0)
                p1v = c2.number_input(f"Partida 1 — {visitante}", 0, 30, key=f"p1v_{j.id}", value=0)
                p2c = c1.number_input(f"Partida 2 — {casa}", 0, 30, key=f"p2c_{j.id}", value=0)
                p2v = c2.number_input(f"Partida 2 — {visitante}", 0, 30, key=f"p2v_{j.id}", value=0)
                if st.button("Enviar placar", key=f"env_{j.id}"):
                    try:
                        J.informar_placar(
                            s, j.id, [(p1c, p1v), (p2c, p2v)], usuario
                        )
                        st.success("Placar enviado! Aguardando confirmação do adversário.")
                        st.rerun()
                    except ErroRegra as e:
                        st.error(str(e))
