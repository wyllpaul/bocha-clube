"""Administração — tudo que só o funcionário faz, em abas.

Campeonatos · Atletas · Equipes · Agenda · Placar · Logins.

Cada aba é um formulário fino que chama um serviço. Nenhuma regra de
negócio mora aqui — a tela só coleta o input, chama a função e mostra o
resultado ou o erro. É o que mantém a lógica testável fora do Streamlit.
"""

from __future__ import annotations

from datetime import date, time

import streamlit as st
from sqlalchemy import select

from _comum import exigir_admin
from bocha.db.models import Equipe, Usuario
from bocha.db.session import sessao
from bocha.domain import Genero, Modalidade, Naipe, Papel, StatusJogo
from bocha.services import auth, campeonatos as C, jogos as J
from bocha.services.auth import ErroAuth
from bocha.services.campeonatos import ErroRegra

admin = exigir_admin()
st.title("🛠️ Administração")

aba_camp, aba_atl, aba_eq, aba_ag, aba_plac, aba_login = st.tabs(
    ["Campeonatos", "Atletas", "Equipes", "Agenda", "Placar", "Logins"]
)


def _seletor_campeonato(s, chave: str):
    camps = C.listar_campeonatos(s)
    if not camps:
        st.info("Crie um campeonato primeiro.")
        return None
    return st.selectbox(
        "Campeonato", [c.id for c in camps],
        format_func=lambda i: next(f"{c.nome} ({c.ano})" for c in camps if c.id == i),
        key=chave,
    )


# ============================================================ CAMPEONATOS
with aba_camp:
    st.subheader("Novo campeonato")
    c1, c2, c3, c4 = st.columns(4)
    ano = c1.number_input("Ano", 2020, 2100, value=date.today().year, step=1)
    genero = c2.selectbox("Gênero", list(Genero), format_func=lambda g: g.extenso)
    modalidade = c3.selectbox("Modalidade", list(Modalidade), format_func=lambda m: m.extenso)
    naipe = c4.selectbox("Naipe", list(Naipe), format_func=lambda n: n.extenso)
    if st.button("Criar campeonato", type="primary"):
        try:
            with sessao() as s:
                camp = C.criar_campeonato(s, int(ano), genero, modalidade, naipe)
            st.success(f"Criado: {camp.nome} ({camp.ano}).")
        except ErroRegra as e:
            st.error(str(e))

    st.divider()
    st.subheader("Campeonatos e grupos")
    with sessao() as s:
        for camp in C.listar_campeonatos(s):
            grupos = C.grupos_do_campeonato(s, camp.id)
            gtxt = ", ".join(g.nome for g in grupos) or "sem grupos"
            with st.expander(f"{camp.nome} ({camp.ano}) — grupos: {gtxt}"):
                novo = st.text_input("Novo grupo (ex.: A)", key=f"g_{camp.id}")
                if st.button("Adicionar grupo", key=f"gb_{camp.id}"):
                    try:
                        with sessao() as s2:
                            C.criar_grupo(s2, camp.id, novo)
                        st.success(f"Grupo {novo.upper()} criado.")
                        st.rerun()
                    except ErroRegra as e:
                        st.error(str(e))


# ================================================================ ATLETAS
with aba_atl:
    st.subheader("Novo atleta")
    c1, c2 = st.columns([3, 1])
    nome = c1.text_input("Nome")
    sexo = c2.selectbox("Sexo", ["M", "F"])
    apelido = st.text_input("Apelido (opcional)")
    if st.button("Cadastrar atleta", type="primary"):
        try:
            with sessao() as s:
                a = C.criar_atleta(s, nome, sexo, apelido or None)
            st.success(f"Atleta {a.nome} cadastrado.")
        except ErroRegra as e:
            st.error(str(e))

    st.divider()
    st.subheader("Atletas cadastrados")
    with sessao() as s:
        atletas = C.listar_atletas(s)
        st.dataframe(
            [{"Nome": a.nome, "Sexo": a.sexo, "Apelido": a.apelido or "—",
              "Tem login": "sim" if a.usuario else "não"} for a in atletas],
            hide_index=True, width="stretch",
        )


# ================================================================ EQUIPES
with aba_eq:
    with sessao() as s:
        camp_id = _seletor_campeonato(s, "eq_camp")
        if camp_id is not None:
            camp = next(c for c in C.listar_campeonatos(s) if c.id == camp_id)
            modalidade = Modalidade(camp.modalidade)
            grupos = C.grupos_do_campeonato(s, camp_id)
            atletas = [a for a in C.listar_atletas(s) if a.sexo == camp.genero]

            st.subheader(f"Nova equipe · {modalidade.extenso}")
            st.caption(f"Selecione {modalidade.qtd_atletas} atleta(s) do naipe {Genero(camp.genero).extenso}.")
            escolhidos = st.multiselect(
                "Atletas", [a.id for a in atletas],
                format_func=lambda i: next(a.nome for a in atletas if a.id == i),
                max_selections=modalidade.qtd_atletas,
            )
            grupo_sel = st.selectbox(
                "Grupo", [None] + [g.id for g in grupos],
                format_func=lambda i: "— sem grupo —" if i is None else next(g.nome for g in grupos if g.id == i),
            )
            nome_custom = st.text_input("Nome da equipe (opcional — padrão é 'A / B')")
            if st.button("Criar equipe", type="primary"):
                try:
                    with sessao() as s2:
                        eq = C.criar_equipe(s2, camp_id, escolhidos, nome_custom or None, grupo_sel)
                    st.success(f"Equipe '{eq.nome}' criada.")
                    st.rerun()
                except ErroRegra as e:
                    st.error(str(e))

            st.divider()
            st.subheader("Equipes deste campeonato")
            equipes = C.equipes_do_campeonato(s, camp_id)
            mapa_grupo = {g.id: g.nome for g in grupos}
            for eq in equipes:
                cols = st.columns([3, 2, 1])
                cols[0].write(f"**{eq.nome}**")
                # troca de grupo direto na listagem
                opcoes = [None] + [g.id for g in grupos]
                idx = opcoes.index(eq.grupo_id) if eq.grupo_id in opcoes else 0
                novo_g = cols[1].selectbox(
                    "Grupo", opcoes, index=idx,
                    format_func=lambda i: "sem grupo" if i is None else mapa_grupo[i],
                    key=f"gsel_{eq.id}", label_visibility="collapsed",
                )
                if novo_g != eq.grupo_id:
                    if cols[2].button("Salvar", key=f"gsave_{eq.id}"):
                        with sessao() as s2:
                            C.definir_grupo_da_equipe(s2, eq.id, novo_g)
                        st.rerun()


# ================================================================= AGENDA
with aba_ag:
    with sessao() as s:
        camp_id = _seletor_campeonato(s, "ag_camp")
        if camp_id is not None:
            equipes = C.equipes_do_campeonato(s, camp_id)
            if len(equipes) < 2:
                st.info("Cadastre pelo menos duas equipes para agendar um jogo.")
            else:
                nomes = {e.id: e.nome for e in equipes}
                st.subheader("Agendar jogo")
                c1, c2 = st.columns(2)
                casa = c1.selectbox("Casa", list(nomes), format_func=lambda i: nomes[i], key="ag_casa")
                visitante = c2.selectbox("Visitante", list(nomes), format_func=lambda i: nomes[i], key="ag_vis")
                c3, c4 = st.columns(2)
                dia = c3.date_input("Data", value=None)
                hora = c4.time_input("Hora", value=None)
                if st.button("Agendar", type="primary"):
                    try:
                        with sessao() as s2:
                            J.agendar_jogo(
                                s2, camp_id, casa, visitante,
                                data_jogo=dia if isinstance(dia, date) else None,
                                hora=hora if isinstance(hora, time) else None,
                            )
                        st.success("Jogo agendado.")
                        st.rerun()
                    except ErroRegra as e:
                        st.error(str(e))


# ================================================================= PLACAR
with aba_plac:
    with sessao() as s:
        camp_id = _seletor_campeonato(s, "pl_camp")
        if camp_id is not None:
            usuario = s.get(Usuario, admin.id)
            nomes = {e.id: e.nome for e in s.scalars(select(Equipe).where(Equipe.campeonato_id == camp_id))}
            jogos = J.listar_jogos(s, campeonato_id=camp_id)
            if not jogos:
                st.info("Nenhum jogo agendado.")
            pendentes = [j for j in jogos if j.status == StatusJogo.AGUARDANDO.value]
            if pendentes:
                st.subheader(f"⏳ Aguardando confirmação ({len(pendentes)})")
                st.caption("Como funcionário, você pode confirmar direto.")
            for j in jogos:
                casa, vis = nomes.get(j.equipe_casa_id, "?"), nomes.get(j.equipe_visitante_id, "?")
                r = J.resultado_do_jogo(j)
                marca = {"agendado": "🕗", "aguardando_confirmacao": "⏳", "confirmado": "✅"}.get(j.status, "")
                with st.expander(f"{marca} {casa} × {vis}"):
                    if r is not None:
                        st.write(f"Atual: {r.partidas_casa} x {r.partidas_visitante} ({r.pontos_casa}-{r.pontos_visitante} pts)")
                    if j.status == StatusJogo.AGUARDANDO.value:
                        if st.button("Confirmar", key=f"ac_{j.id}", type="primary"):
                            J.confirmar_placar(s, j.id, usuario)
                            st.rerun()
                    c1, c2 = st.columns(2)
                    p1c = c1.number_input(f"P1 {casa}", 0, 30, key=f"a1c_{j.id}")
                    p1v = c2.number_input(f"P1 {vis}", 0, 30, key=f"a1v_{j.id}")
                    p2c = c1.number_input(f"P2 {casa}", 0, 30, key=f"a2c_{j.id}")
                    p2v = c2.number_input(f"P2 {vis}", 0, 30, key=f"a2v_{j.id}")
                    if st.button("Salvar placar (oficial)", key=f"as_{j.id}"):
                        try:
                            J.informar_placar(s, j.id, [(p1c, p1v), (p2c, p2v)], usuario)
                            st.success("Placar salvo e confirmado.")
                            st.rerun()
                        except ErroRegra as e:
                            st.error(str(e))


# ================================================================= LOGINS
with aba_login:
    st.subheader("Criar login de atleta")
    st.caption("Dá ao atleta acesso para informar o placar dos próprios jogos.")
    with sessao() as s:
        sem_login = [a for a in C.listar_atletas(s) if not a.usuario]
        if not sem_login:
            st.info("Todos os atletas cadastrados já têm login.")
        else:
            aid = st.selectbox(
                "Atleta", [a.id for a in sem_login],
                format_func=lambda i: next(a.nome for a in sem_login if a.id == i),
            )
            login = st.text_input("Login (ex.: primeiro nome)")
            senha = st.text_input("Senha inicial", type="password")
            if st.button("Criar login de atleta", type="primary"):
                try:
                    with sessao() as s2:
                        auth.criar_usuario(s2, login, senha, Papel.ATLETA, atleta_id=aid)
                    st.success(f"Login '{login}' criado.")
                    st.rerun()
                except ErroAuth as e:
                    st.error(str(e))

    st.divider()
    st.subheader("Criar outro administrador")
    st.caption("Para um segundo funcionário. Admin informa qualquer placar e administra tudo.")
    login_a = st.text_input("Login do admin", key="adm_login")
    senha_a = st.text_input("Senha", type="password", key="adm_senha")
    if st.button("Criar administrador"):
        try:
            with sessao() as s:
                auth.criar_usuario(s, login_a, senha_a, Papel.ADMIN)
            st.success(f"Administrador '{login_a}' criado.")
        except ErroAuth as e:
            st.error(str(e))
