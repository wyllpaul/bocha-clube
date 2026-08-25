"""
Autenticação e gestão de logins.

O clube quer tirar do funcionário a tarefa de subir resultado: cada atleta
tem login para informar o placar dos próprios jogos. Isso obriga a guardar
senhas — e senha guardada errado é o pior tipo de bug. As decisões aqui:

  * Nunca guardamos a senha. Guardamos o hash PBKDF2-HMAC-SHA256 com um salt
    aleatório por usuário. PBKDF2 é da biblioteca padrão (hashlib): zero
    dependência nova, e é o que o resto do projeto valoriza. O porquê de não
    ter escolhido bcrypt/argon2 está no ADR 0003.
  * O número de iterações vem de config (BOCHA_PBKDF2_ITERACOES) para poder
    subir com o tempo. O hash guarda as iterações usadas, então senhas
    antigas continuam validando mesmo depois de você aumentar o custo.

⚠️ Sobre o alcance disto: hash de senha protege o BANCO (se vazar, ninguém
lê as senhas). Não substitui HTTPS nem sessão real — o Streamlit mantém o
"logado" na sessão do navegador. Para uso interno do clube é adequado; o
ADR 0003 registra o que fazer se um dia precisar de mais.
"""

from __future__ import annotations

import hashlib
import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import PBKDF2_ITERACOES
from ..db.models import Atleta, Usuario
from ..domain import Papel


class ErroAuth(Exception):
    """Falha esperada de autenticação/gestão de login (login duplicado etc.)."""


def _hash(senha: str, salt: str, iteracoes: int) -> str:
    """
    Deriva o hash e devolve no formato 'iteracoes$hexdigest'.

    Guardar as iterações JUNTO do hash é o que permite aumentar o custo no
    futuro sem invalidar as senhas já cadastradas: a verificação relê o
    número que foi usado quando aquela senha foi gravada.
    """
    dk = hashlib.pbkdf2_hmac(
        "sha256", senha.encode("utf-8"), salt.encode("utf-8"), iteracoes
    )
    return f"{iteracoes}${dk.hex()}"


def definir_senha(usuario: Usuario, senha: str) -> None:
    """Gera salt novo e grava o hash. Usado ao criar login e ao redefinir."""
    if len(senha) < 4:
        # Trava mínima de sanidade. Não é política de senha forte — é uso
        # interno; a intenção é evitar senha vazia por engano.
        raise ErroAuth("A senha precisa de pelo menos 4 caracteres.")
    salt = secrets.token_hex(16)
    usuario.senha_salt = salt
    usuario.senha_hash = _hash(senha, salt, PBKDF2_ITERACOES)


def conferir_senha(usuario: Usuario, senha: str) -> bool:
    """
    Compara em tempo constante. Relê as iterações gravadas no hash.

    `compare_digest` evita o vazamento por tempo de resposta (timing attack);
    é exagero para um clube, mas é uma linha e não custa nada.
    """
    try:
        iteracoes_txt, _hex = usuario.senha_hash.split("$", 1)
        iteracoes = int(iteracoes_txt)
    except (ValueError, AttributeError):
        return False
    calculado = _hash(senha, usuario.senha_salt, iteracoes)
    return secrets.compare_digest(calculado, usuario.senha_hash)


def criar_usuario(
    s: Session,
    login: str,
    senha: str,
    papel: Papel = Papel.ATLETA,
    atleta_id: int | None = None,
) -> Usuario:
    """
    Cria um login. Recusa login repetido (comparando sem caixa).

    A checagem de duplicidade é feita aqui além da UniqueConstraint do banco
    para dar uma mensagem clara em vez de um IntegrityError cru — e para
    tratar 'Joao' e 'joao' como o mesmo login.
    """
    login = login.strip()
    if not login:
        raise ErroAuth("Informe um login.")
    existe = s.scalar(
        select(Usuario).where(func.lower(Usuario.login) == login.lower())
    )
    if existe:
        raise ErroAuth(f"Já existe um login '{login}'.")
    if atleta_id is not None:
        # Um atleta só pode ter um login (a coluna é única, mas checamos
        # antes para explicar em vez de estourar).
        ja = s.scalar(select(Usuario).where(Usuario.atleta_id == atleta_id))
        if ja:
            raise ErroAuth("Este atleta já tem um login.")

    u = Usuario(login=login, papel=papel.value, atleta_id=atleta_id)
    definir_senha(u, senha)
    s.add(u)
    s.flush()  # para já ter o id disponível a quem chamou
    return u


def autenticar(s: Session, login: str, senha: str) -> Usuario | None:
    """Devolve o usuário se login+senha batem e ele está ativo; senão None."""
    u = s.scalar(
        select(Usuario).where(func.lower(Usuario.login) == login.strip().lower())
    )
    if u is None or not u.ativo:
        return None
    if not conferir_senha(u, senha):
        return None
    u.ultimo_acesso = func.now()
    return u


def garantir_admin_inicial(s: Session, login: str, senha: str) -> Usuario | None:
    """
    Cria o PRIMEIRO admin se ainda não existe nenhum admin no banco.

    É a saída do problema do ovo e da galinha: sem admin, ninguém cria
    logins pela tela. Idempotente: se já houver qualquer admin, não faz
    nada e devolve None. Chamado por scripts/cli.py criar-admin.
    """
    existe_admin = s.scalar(
        select(func.count()).select_from(Usuario).where(Usuario.papel == Papel.ADMIN.value)
    )
    if existe_admin:
        return None
    return criar_usuario(s, login, senha, papel=Papel.ADMIN)


def atleta_do_usuario(s: Session, usuario: Usuario) -> Atleta | None:
    """Atalho: o atleta vinculado a um login (None para admin sem vínculo)."""
    if usuario.atleta_id is None:
        return None
    return s.get(Atleta, usuario.atleta_id)
