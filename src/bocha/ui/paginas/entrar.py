"""Entrar / Minha conta.

Login por usuário (atleta ou funcionário). Se já logado, mostra os dados da
conta e permite trocar a própria senha — coisa que o atleta consegue fazer
sozinho, sem depender do funcionário.
"""

from __future__ import annotations

import streamlit as st

from _comum import usuario_logado
from bocha.db.session import sessao
from bocha.services import auth
from bocha.services.auth import ErroAuth

u = usuario_logado()

if u is None:
    st.title("🔑 Entrar")
    st.caption(
        "Cada atleta tem um login para informar o placar dos próprios jogos. "
        "O funcionário do clube usa o login de administrador."
    )
    login = st.text_input("Login")
    senha = st.text_input("Senha", type="password")
    if st.button("Entrar", type="primary"):
        with sessao() as s:
            usuario = auth.autenticar(s, login, senha)
            if usuario is None:
                st.error("Login ou senha incorretos.")
            else:
                st.session_state["usuario_id"] = usuario.id
                st.rerun()
    st.caption(
        "Não tem login? Peça ao funcionário do clube — ele cadastra o seu "
        "acesso na área de administração."
    )
else:
    st.title("👤 Minha conta")
    papel = "Funcionário (administrador)" if u.papel == "admin" else "Atleta"
    st.write(f"**Login:** {u.login}")
    st.write(f"**Perfil:** {papel}")

    st.divider()
    st.subheader("Trocar minha senha")
    nova = st.text_input("Nova senha", type="password", key="nova")
    conf = st.text_input("Repita a nova senha", type="password", key="conf")
    if st.button("Salvar nova senha"):
        if nova != conf:
            st.error("As senhas não conferem.")
        else:
            try:
                with sessao() as s:
                    usuario = s.get(type(u), u.id)
                    auth.definir_senha(usuario, nova)
                st.success("Senha alterada.")
            except ErroAuth as e:
                st.error(str(e))

    st.divider()
    if st.button("Sair"):
        st.session_state.pop("usuario_id", None)
        st.rerun()
