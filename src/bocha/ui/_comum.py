"""Helpers compartilhados pelas páginas do Streamlit.

Diferença importante para o projeto de corridas: lá o login era uma senha
única do clube. Aqui cada ATLETA tem login próprio, porque a regra de
negócio é o atleta informar o próprio placar. Então o "quem está logado" é
um usuário de verdade (com papel), guardado na sessão do navegador pelo id.
"""

from __future__ import annotations

import sys
from pathlib import Path

# permite rodar com `streamlit run src/bocha/ui/app.py` sem instalar o pacote
RAIZ = Path(__file__).resolve().parents[3]
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))

import streamlit as st

from bocha.db.models import Usuario
from bocha.db.session import sessao
from bocha.domain import Papel


def _descrever_banco() -> str:
    """Identifica o banco SEM revelar a senha (para telas de erro)."""
    from bocha.config import DATABASE_URL

    try:
        from sqlalchemy.engine import make_url

        u = make_url(DATABASE_URL)
        if u.drivername.startswith("sqlite"):
            return f"SQLite em `{u.database}`"
        porta = f":{u.port}" if u.port else " (porta não informada)"
        return f"`{u.drivername}` em `{u.host}{porta}/{u.database}`"
    except Exception:  # noqa: BLE001
        return "(não consegui interpretar BOCHA_DB_URL)"


def preparar_banco() -> None:
    """
    Cria o schema e, se não conseguir, explica o que fazer.

    Sem isso, uma senha errada nos Secrets vira um muro de traceback do
    SQLAlchemy que não diz nada sobre a causa. O Neon hiberna, então
    acordamos o banco antes (com spinner) em vez de estourar no primeiro
    acesso do dia.
    """
    from sqlalchemy.exc import SQLAlchemyError

    from bocha.db.session import criar_schema, esperar_banco

    # Separamos DOIS momentos que falham por motivos bem diferentes:
    #  - conectar (esperar_banco): aí sim é URL/senha/sslmode/hibernação;
    #  - preparar o schema (criar_schema): aqui o banco JÁ conectou, então a
    #    causa é outra (ex.: corrida de criação de tabela). Mostrar as dicas
    #    de senha nesse caso só confunde — foi o que aconteceu no 1º deploy.
    try:
        with st.spinner("Acordando o banco de dados…"):
            esperar_banco()
    except SQLAlchemyError as e:
        detalhe = str(e).splitlines()[0][:300]
        st.title("🔌 Não consegui conectar no banco")
        st.write(f"Tentei: {_descrever_banco()}")
        st.code(detalhe, language="text")
        st.markdown(
            """
**O que costuma ser (o app não chegou a conectar):**

1. **Banco ainda acordando.** O Neon hiberna após alguns minutos sem uso;
   recarregar a página costuma resolver.
2. **Senha errada** em `BOCHA_DB_URL`. Se você a redefiniu no Neon,
   atualize também nos *Secrets* do app.
3. **Caracteres especiais na senha.** `@ / # % :` quebram a URL e precisam
   ser codificados. O mais simples é usar senha só com letras e números.
4. **Faltou `?sslmode=require`** no fim — o Neon exige TLS.
            """
        )
        st.stop()

    try:
        criar_schema()
    except SQLAlchemyError as e:
        detalhe = str(e).splitlines()[0][:300]
        st.title("🗄️ Conectei, mas falhei ao preparar as tabelas")
        st.write(f"Banco: {_descrever_banco()} — a conexão funcionou.")
        st.code(detalhe, language="text")
        st.markdown(
            """
**Repare:** o banco **conectou** (então URL, senha e `sslmode` estão certos).
O erro foi ao criar/verificar o schema.

- **Recarregar a página costuma resolver.** Se foi uma corrida de criação de
  tabela no primeiro acesso, a nova versão serializa isso e o segundo acesso
  encontra tudo pronto.
- Se persistir, veja `docs/06-MANUTENCAO.md` (seção de schema/migração).
            """
        )
        st.stop()

    # Cria o primeiro admin a partir do Secret, se houver senha configurada.
    #
    # Por que aqui e não só no cli.py: em produção (Streamlit Cloud + Neon) a
    # máquina do clube pode não conseguir abrir conexão direta com o Postgres
    # (muitas redes bloqueiam a porta 5432), então rodar `criar-admin` local
    # não é garantido. Fazer o app usar BOCHA_LOGIN_ADMIN/BOCHA_SENHA_ADMIN
    # resolve o ovo-e-galinha sem exigir acesso direto ao banco.
    #
    # É seguro rodar a cada carga: garantir_admin_inicial só cria SE ainda não
    # existir nenhum admin. Depois de criado, trocar a senha do Secret não
    # muda a senha do admin — a troca é feita em "Minha conta". O Secret é só
    # a semente do primeiro acesso.
    _semear_admin_inicial()
    return


def _semear_admin_inicial() -> None:
    from bocha.config import LOGIN_ADMIN_INICIAL, SENHA_ADMIN_INICIAL

    if not SENHA_ADMIN_INICIAL:
        return  # sem senha configurada, não há o que semear
    try:
        from bocha.services import auth

        with sessao() as s:
            auth.garantir_admin_inicial(s, LOGIN_ADMIN_INICIAL, SENHA_ADMIN_INICIAL)
    except Exception:  # noqa: BLE001
        # não derruba o app por causa disto; se falhar, o login apenas não
        # existirá e o cli.py continua sendo o caminho alternativo.
        pass


# --------------------------------------------------------------------- login
def usuario_logado() -> Usuario | None:
    """
    Devolve o Usuario logado nesta sessão de navegador, ou None.

    Guardamos só o id na sessão e RECARREGAMOS o objeto a cada rerun. É mais
    seguro (papel/ativo sempre atuais) e evita objeto SQLAlchemy destacado
    de sessão, que estoura ao acessar atributo.
    """
    uid = st.session_state.get("usuario_id")
    if uid is None:
        return None
    with sessao() as s:
        u = s.get(Usuario, uid)
        if u is None or not u.ativo:
            st.session_state.pop("usuario_id", None)
            return None
        # desanexa com os campos já carregados para uso fora da sessão
        s.expunge(u)
        return u


def eh_admin() -> bool:
    u = usuario_logado()
    return u is not None and u.papel == Papel.ADMIN.value


def exigir_login() -> Usuario:
    """Bloqueia a página se ninguém está logado. Devolve o usuário."""
    u = usuario_logado()
    if u is None:
        st.title("🔒 Faça login")
        st.info("Esta página é para atletas e para o funcionário. Use a página **Entrar**.")
        st.stop()
    return u  # type: ignore[return-value]


def exigir_admin() -> Usuario:
    """Bloqueia a página se quem está logado não é admin (funcionário)."""
    u = exigir_login()
    if u.papel != Papel.ADMIN.value:
        st.title("🔐 Área do funcionário")
        st.warning("Só o funcionário do clube tem acesso a esta área.")
        st.stop()
    return u


def barra_usuario() -> None:
    """Mostra quem está logado (e um botão de sair) no alto da barra lateral."""
    u = usuario_logado()
    with st.sidebar:
        if u is None:
            st.caption("Você não está logado.")
        else:
            papel = "Funcionário" if u.papel == Papel.ADMIN.value else "Atleta"
            st.caption(f"👤 **{u.login}** · {papel}")
            if st.button("Sair", width="stretch"):
                st.session_state.pop("usuario_id", None)
                st.rerun()
