"""
Jogos e placares — onde vive a regra de negócio que motivou o projeto.

O clube quer tirar do funcionário a tarefa de lançar resultado. Então:

  * Um ATLETA pode informar o placar de um jogo em que a SUA equipe joga.
    Como quem informa é parte interessada, o placar entra como
    AGUARDANDO_CONFIRMACAO e só vira oficial quando o adversário (ou o
    funcionário) confirma. É a trava que torna o auto-lançamento confiável.
  * O ADMIN (funcionário) pode informar o placar de QUALQUER jogo, e o dele
    já entra CONFIRMADO — ele é a autoridade.
  * Toda ação grava um EventoPlacar (quem, o quê, quando). Nada é apagado;
    corrigir um placar é um evento novo, não a substituição silenciosa do
    anterior.

O modo de confirmação é ligável/desligável por config (BOCHA_CONFIRMAR_PLACAR):
clubes onde disputa não é problema podem deixar o placar de atleta já
oficial. Nada disso muda a classificação, que sempre lê só o que está
CONFIRMADO — ver services/classificacao.py.
"""

from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..config import CONFIRMAR_PLACAR
from ..db.models import (
    Equipe, EquipeAtleta, Jogo, Partida, Usuario, EventoPlacar,
)
from ..domain import PlacarPartida, Papel, StatusJogo, consolidar
from .campeonatos import ErroRegra


# ------------------------------------------------------------- agendamento
def agendar_jogo(
    s: Session,
    campeonato_id: int,
    equipe_casa_id: int,
    equipe_visitante_id: int,
    data_jogo: date | None = None,
    hora: time | None = None,
    grupo_id: int | None = None,
    fase: str = "grupo",
) -> Jogo:
    """
    Marca um jogo. Valida o mínimo que evita jogo impossível.

    Uma equipe não joga contra si mesma, e as duas equipes têm de ser do
    mesmo campeonato — checagens baratas que poupam uma classificação
    corrompida lá na frente.
    """
    if equipe_casa_id == equipe_visitante_id:
        raise ErroRegra("Uma equipe não joga contra ela mesma.")
    casa = s.get(Equipe, equipe_casa_id)
    visitante = s.get(Equipe, equipe_visitante_id)
    if casa is None or visitante is None:
        raise ErroRegra("Equipe não encontrada.")
    if casa.campeonato_id != campeonato_id or visitante.campeonato_id != campeonato_id:
        raise ErroRegra("As duas equipes precisam ser do mesmo campeonato.")

    j = Jogo(
        campeonato_id=campeonato_id,
        grupo_id=grupo_id if grupo_id is not None else casa.grupo_id,
        fase=fase,
        equipe_casa_id=equipe_casa_id,
        equipe_visitante_id=equipe_visitante_id,
        data=data_jogo,
        hora=hora,
        status=StatusJogo.AGENDADO.value,
    )
    s.add(j)
    s.flush()
    return j


# ---------------------------------------------------------------- permissão
def usuario_pode_informar(s: Session, jogo: Jogo, usuario: Usuario) -> bool:
    """
    Quem pode mexer no placar deste jogo?

    Admin: sempre. Atleta: só se joga neste jogo (está numa das equipes).
    Esta função é a única fonte da verdade sobre a permissão — a tela
    pergunta a ela, não recalcula por conta própria.
    """
    if usuario.papel == Papel.ADMIN.value:
        return True
    if usuario.atleta_id is None:
        return False
    return _atleta_esta_no_jogo(s, jogo, usuario.atleta_id)


def _atleta_esta_no_jogo(s: Session, jogo: Jogo, atleta_id: int) -> bool:
    equipes = {jogo.equipe_casa_id, jogo.equipe_visitante_id}
    achou = s.scalar(
        select(func.count())
        .select_from(EquipeAtleta)
        .where(
            EquipeAtleta.atleta_id == atleta_id,
            EquipeAtleta.equipe_id.in_(equipes),
        )
    )
    return bool(achou)


def _equipe_do_atleta_no_jogo(s: Session, jogo: Jogo, atleta_id: int) -> int | None:
    """Qual das duas equipes é a do atleta — usado para saber quem confirma."""
    for eid in (jogo.equipe_casa_id, jogo.equipe_visitante_id):
        tem = s.scalar(
            select(func.count()).select_from(EquipeAtleta).where(
                EquipeAtleta.equipe_id == eid,
                EquipeAtleta.atleta_id == atleta_id,
            )
        )
        if tem:
            return eid
    return None


# ------------------------------------------------------------ lançar placar
def informar_placar(
    s: Session,
    jogo_id: int,
    partidas: list[tuple[int, int]],
    usuario: Usuario,
) -> Jogo:
    """
    Registra o placar de um jogo. `partidas` = [(casa, visitante), ...].

    Regras:
      * Só admin ou atleta do jogo (usuario_pode_informar).
      * Admin -> CONFIRMADO na hora. Atleta -> AGUARDANDO (se a confirmação
        estiver ligada) ou CONFIRMADO (modo simples).
      * Substitui as partidas anteriores por completo (corrigir é
        re-informar), mas registra um EventoPlacar 'corrigiu' quando já
        havia placar — o histórico não some.
    """
    jogo = s.get(Jogo, jogo_id)
    if jogo is None:
        raise ErroRegra("Jogo não encontrado.")
    if not usuario_pode_informar(s, jogo, usuario):
        raise ErroRegra("Você só pode informar o placar dos seus próprios jogos.")

    limpas = _validar_partidas(partidas)

    ja_tinha = bool(jogo.partidas)
    # Reatribuir a coleção pela RELAÇÃO (e não inserir por jogo_id solto): o
    # cascade delete-orphan apaga as partidas antigas, e a coleção em memória
    # fica coerente na mesma sessão. Inserir por FK deixaria jogo.partidas
    # desatualizado e a classificação leria o jogo como sem placar.
    jogo.partidas = [
        Partida(numero=i, pontos_casa=c, pontos_visitante=v)
        for i, (c, v) in enumerate(limpas, start=1)
    ]

    eh_admin = usuario.papel == Papel.ADMIN.value
    if eh_admin or not CONFIRMAR_PLACAR:
        jogo.status = StatusJogo.CONFIRMADO.value
        jogo.confirmado_por_id = usuario.id
        jogo.confirmado_em = datetime.now()
    else:
        jogo.status = StatusJogo.AGUARDANDO.value
        jogo.confirmado_por_id = None
        jogo.confirmado_em = None

    jogo.informado_por_id = usuario.id
    jogo.informado_em = datetime.now()

    s.add(EventoPlacar(
        jogo_id=jogo.id,
        usuario_id=usuario.id,
        acao="corrigiu" if ja_tinha else "informou",
        detalhe=_texto_placar(limpas),
    ))
    s.flush()
    return jogo


def confirmar_placar(s: Session, jogo_id: int, usuario: Usuario) -> Jogo:
    """
    Confirma um placar que estava AGUARDANDO.

    Quem confirma tem de ser o ADVERSÁRIO (um atleta da OUTRA equipe) ou o
    admin. Isso fecha o ciclo do auto-lançamento: um lado informa, o outro
    referenda. Um atleta não confirma o placar que ele mesmo informou —
    seria confirmar-se a si próprio.
    """
    jogo = s.get(Jogo, jogo_id)
    if jogo is None:
        raise ErroRegra("Jogo não encontrado.")
    if jogo.status != StatusJogo.AGUARDANDO.value:
        raise ErroRegra("Este jogo não está aguardando confirmação.")

    eh_admin = usuario.papel == Papel.ADMIN.value
    if not eh_admin:
        if usuario.atleta_id is None or not _atleta_esta_no_jogo(s, jogo, usuario.atleta_id):
            raise ErroRegra("Só quem jogou (ou o funcionário) pode confirmar.")
        # não pode confirmar o próprio lançamento
        if jogo.informado_por_id == usuario.id:
            raise ErroRegra("Quem informou o placar não pode confirmá-lo — peça ao adversário.")
        # tem de ser da equipe adversária a quem informou
        minha_equipe = _equipe_do_atleta_no_jogo(s, jogo, usuario.atleta_id)
        equipe_de_quem_informou = _equipe_de_usuario_no_jogo(s, jogo, jogo.informado_por_id)
        if minha_equipe is not None and minha_equipe == equipe_de_quem_informou:
            raise ErroRegra("A confirmação precisa vir da equipe adversária.")

    jogo.status = StatusJogo.CONFIRMADO.value
    jogo.confirmado_por_id = usuario.id
    jogo.confirmado_em = datetime.now()
    s.add(EventoPlacar(jogo_id=jogo.id, usuario_id=usuario.id, acao="confirmou"))
    s.flush()
    return jogo


def _equipe_de_usuario_no_jogo(s: Session, jogo: Jogo, usuario_id: int | None) -> int | None:
    if usuario_id is None:
        return None
    u = s.get(Usuario, usuario_id)
    if u is None or u.atleta_id is None:
        return None
    return _equipe_do_atleta_no_jogo(s, jogo, u.atleta_id)


# --------------------------------------------------------------- validação
def _validar_partidas(partidas: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """
    Confere o básico de um placar antes de gravar.

    Não trava em "tem de ser exatamente 12": o alvo é padrão, não regra
    rígida (uma partida pode acabar por tempo). Trava sim em placar vazio,
    número negativo e partida empatada (não define set) — dados que
    quebrariam o cálculo depois.
    """
    if not partidas:
        raise ErroRegra("Informe pelo menos uma partida.")
    limpas: list[tuple[int, int]] = []
    for i, (c, v) in enumerate(partidas, start=1):
        if c < 0 or v < 0:
            raise ErroRegra(f"Partida {i}: pontos não podem ser negativos.")
        if c == v:
            raise ErroRegra(
                f"Partida {i}: empate ({c} a {v}) não define vencedor da partida."
            )
        limpas.append((int(c), int(v)))
    return limpas


def _texto_placar(partidas: list[tuple[int, int]]) -> str:
    return ", ".join(f"{c}-{v}" for c, v in partidas)


# ------------------------------------------------------------------ leitura
def listar_jogos(
    s: Session,
    campeonato_id: int | None = None,
    grupo_id: int | None = "todos",  # type: ignore[assignment]
    status: str | None = None,
) -> list[Jogo]:
    q = (
        select(Jogo)
        .options(selectinload(Jogo.partidas))
        .order_by(Jogo.data.is_(None), Jogo.data, Jogo.hora)
    )
    if campeonato_id is not None:
        q = q.where(Jogo.campeonato_id == campeonato_id)
    if grupo_id != "todos":
        q = q.where(Jogo.grupo_id == grupo_id)
    if status is not None:
        q = q.where(Jogo.status == status)
    return list(s.scalars(q))


def jogos_do_atleta(s: Session, atleta_id: int) -> list[Jogo]:
    """
    Jogos em que o atleta joga — a base da tela 'Meus Jogos'.

    Junta pelas duas pontas (casa e visitante) via as equipes do atleta.
    """
    ids_equipes = select(EquipeAtleta.equipe_id).where(
        EquipeAtleta.atleta_id == atleta_id
    )
    q = (
        select(Jogo)
        .options(selectinload(Jogo.partidas))
        .where(
            or_(
                Jogo.equipe_casa_id.in_(ids_equipes),
                Jogo.equipe_visitante_id.in_(ids_equipes),
            )
        )
        .order_by(Jogo.data.is_(None), Jogo.data, Jogo.hora)
    )
    return list(s.scalars(q))


def resultado_do_jogo(jogo: Jogo):
    """Consolida as partidas de um jogo (ou None se ainda não tem placar)."""
    if not jogo.partidas:
        return None
    return consolidar(
        [PlacarPartida(p.pontos_casa, p.pontos_visitante) for p in jogo.partidas]
    )
