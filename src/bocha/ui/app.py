"""
Painel de Bocha do Clube — ponto de entrada.

    streamlit run src/bocha/ui/app.py

Navegação explícita (st.navigation) em vez da pasta mágica `pages/`, pelo
mesmo motivo do projeto de corridas: o menu automático usa o NOME DO ARQUIVO,
o que forçaria emoji/acento no nome — e isso quebra ao descompactar no
Windows (aparecem páginas duplicadas ilegíveis). Aqui os arquivos têm nomes
ASCII e o rótulo bonito é definido neste código. Por isso a pasta se chama
`paginas/`, não `pages/` (senão o Streamlit a descobriria e duplicaria o menu).

O menu MUDA conforme quem está logado: visitante vê só o público; atleta
ganha "Meus Jogos"; funcionário ganha a "Administração". Isso é possível
porque montamos o dicionário de navegação em tempo de execução.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st

# ⚠ ORDEM IMPORTA: set_page_config precisa ser o PRIMEIRO comando Streamlit
# do script. Qualquer import que toque no Streamlit antes disso faz o
# framework achar que a página já começou. Por isso os imports do projeto
# vêm DEPOIS desta chamada.
st.set_page_config(
    page_title="Bocha do Clube",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from _comum import barra_usuario, eh_admin, preparar_banco, usuario_logado  # noqa: E402
from bocha.domain import Papel  # noqa: E402

preparar_banco()
barra_usuario()

AQUI = Path(__file__).resolve().parent / "paginas"

# páginas públicas (qualquer um vê)
publico = [
    st.Page(AQUI / "visao_geral.py", title="Classificação", icon="🏆", default=True),
    st.Page(AQUI / "jogos.py", title="Jogos", icon="📅"),
]

menu: dict[str, list] = {"Painel": publico}

u = usuario_logado()
if u is not None and u.papel == Papel.ATLETA.value:
    menu["Atleta"] = [
        st.Page(AQUI / "meus_jogos.py", title="Meus Jogos", icon="🎽"),
    ]
if eh_admin():
    menu["Administração"] = [
        st.Page(AQUI / "administracao.py", title="Administração", icon="🛠️"),
    ]

# a página de login fica sempre disponível; troca de rótulo se já logado
rotulo_login = "Minha conta" if u is not None else "Entrar"
menu["Conta"] = [st.Page(AQUI / "entrar.py", title=rotulo_login, icon="🔑")]

st.navigation(menu, position="top").run()
