"""
Configuração central.

Ordem de precedência (a primeira que existir vence):
    1. st.secrets   -> Streamlit Community Cloud
    2. variável de ambiente
    3. default do código

É o que permite o MESMO código rodar no notebook (SQLite), no Streamlit
Cloud (Postgres/Neon) e num contêiner Docker, sem `if ambiente == ...`.

O padrão foi copiado do projeto de corridas do clube de propósito: quando
existir o portal com um botão para cada sistema, ter a mesma forma de
configurar todos reduz a chance de erro no deploy.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _carregar_dotenv() -> None:
    """
    Lê o .env da raiz do projeto, se existir.

    Feito à mão (em vez de python-dotenv) para não adicionar dependência
    por causa de 15 linhas. Não sobrescreve variável que já exista no
    ambiente — o ambiente sempre vence sobre o arquivo.
    """
    arquivo = Path(__file__).resolve().parents[2] / ".env"
    if not arquivo.exists():
        return
    for linha in arquivo.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        chave, valor = chave.strip(), valor.strip()
        if valor[:1] == valor[-1:] and valor[:1] in ("'", '"'):
            valor = valor[1:-1]
        os.environ.setdefault(chave, valor)


_carregar_dotenv()


_CAMINHOS_SECRETS = (
    Path(".streamlit/secrets.toml"),
    Path.home() / ".streamlit" / "secrets.toml",
)


def _tem_secrets() -> bool:
    """
    Só vale consultar st.secrets se houver arquivo de segredos.

    Sem esse cuidado, tocar em `st.secrets` num app sem secrets.toml pode
    emitir um comando Streamlit (aviso na tela) ANTES do set_page_config e
    quebrar a inicialização em algumas versões.
    """
    try:
        return any(p.exists() for p in _CAMINHOS_SECRETS)
    except OSError:
        return False


def _secret(chave: str, default: str = "") -> str:
    """
    Lê de st.secrets se estiver DENTRO de um app Streamlit; senão, do ambiente.

    O teste `"streamlit" in sys.modules` é proposital: nunca importamos o
    Streamlit aqui. No processo do CLI o módulo não está carregado e a
    função nem tenta — evita o spam de "missing ScriptRunContext!" que o
    Streamlit cospe a cada acesso a st.secrets fora de um script run.
    """
    st = sys.modules.get("streamlit")
    if st is not None and _tem_secrets():
        try:
            if st.runtime.exists() and chave in st.secrets:
                return str(st.secrets[chave])
        except Exception:  # noqa: BLE001 — sem secrets.toml, versão antiga, etc.
            pass
    return os.getenv(chave, default)


RAIZ = Path(__file__).resolve().parents[2]
DATA_DIR = Path(_secret("BOCHA_DATA_DIR", str(RAIZ / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# SQLite local por padrão. Em produção:
#   postgresql+psycopg://usuario:senha@host.neon.tech/bocha?sslmode=require
DATABASE_URL = _secret("BOCHA_DB_URL", f"sqlite:///{DATA_DIR / 'bocha.db'}")

# Senha do primeiro administrador (o funcionário). Usada só na SEMENTE
# inicial (scripts/cli.py criar-admin): cria um usuário admin quando o banco
# ainda não tem nenhum. Depois disso, a gestão de logins é pela tela.
# Vazio = não cria admin automático (você cria pelo CLI informando a senha).
SENHA_ADMIN_INICIAL = _secret("BOCHA_SENHA_ADMIN", "")

# Login do primeiro administrador.
LOGIN_ADMIN_INICIAL = _secret("BOCHA_LOGIN_ADMIN", "admin")

# Regra de confirmação do placar auto-lançado.
#   "1" (padrão) -> placar informado por ATLETA fica AGUARDANDO até o
#                   adversário ou o funcionário confirmar. É a trava que
#                   torna o auto-lançamento confiável.
#   "0"          -> placar de atleta já entra oficial (modo simples, para
#                   clubes onde todos se conhecem e disputa não é problema).
# Placar lançado por ADMIN é sempre oficial, independentemente disto.
CONFIRMAR_PLACAR = _secret("BOCHA_CONFIRMAR_PLACAR", "1") not in ("0", "false", "False", "")

# Iterações do PBKDF2 no hash de senha. Fica em config para poder subir com
# o tempo (hardware melhora) sem caçar a constante no código. Ver ADR 0003.
PBKDF2_ITERACOES = int(_secret("BOCHA_PBKDF2_ITERACOES", "240000"))


def usando_postgres() -> bool:
    return DATABASE_URL.startswith("postgres")
