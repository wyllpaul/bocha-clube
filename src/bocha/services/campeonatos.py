"""
Gestão da estrutura do campeonato: campeonatos, grupos, atletas e equipes.

Estas são as operações de administração (feitas pelo funcionário). Ficam
aqui, e não na tela, para que a UI só desenhe formulário e chame função —
a regra de "quantos atletas cabem numa equipe", por exemplo, é do domínio,
não do Streamlit.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db.models import (
    Atleta, Campeonato, Equipe, EquipeAtleta, Grupo,
)
from ..domain import Genero, Modalidade, Naipe, nome_campeonato


class ErroRegra(Exception):
    """Violação de uma regra de negócio, com mensagem para mostrar ao usuário."""


# ------------------------------------------------------------------ atletas
def criar_atleta(
    s: Session, nome: str, sexo: str, apelido: str | None = None,
    telefone: str | None = None,
) -> Atleta:
    nome = nome.strip()
    if not nome:
        raise ErroRegra("Informe o nome do atleta.")
    if sexo not in ("M", "F"):
        raise ErroRegra("Sexo deve ser 'M' ou 'F'.")
    a = Atleta(nome=nome, sexo=sexo, apelido=(apelido or None), telefone=(telefone or None))
    s.add(a)
    s.flush()
    return a


def listar_atletas(s: Session, apenas_ativos: bool = True) -> list[Atleta]:
    q = select(Atleta).order_by(Atleta.nome)
    if apenas_ativos:
        q = q.where(Atleta.ativo.is_(True))
    return list(s.scalars(q))


# -------------------------------------------------------------- campeonatos
def criar_campeonato(
    s: Session,
    ano: int,
    genero: Genero,
    modalidade: Modalidade,
    naipe: Naipe,
    nome: str | None = None,
    pontos_por_partida: int = 12,
) -> Campeonato:
    """
    Cria um campeonato. O nome, se não vier, é montado pelo domínio.

    A restrição única (ano+genero+modalidade+naipe) é a real garantia contra
    duplicidade; aqui damos a mensagem amigável antes de o banco reclamar.
    """
    existe = s.scalar(
        select(Campeonato).where(
            Campeonato.ano == ano,
            Campeonato.genero == genero.value,
            Campeonato.modalidade == modalidade.value,
            Campeonato.naipe == naipe.value,
        )
    )
    if existe:
        raise ErroRegra("Já existe este campeonato neste ano.")

    camp = Campeonato(
        ano=ano,
        genero=genero.value,
        modalidade=modalidade.value,
        naipe=naipe.value,
        nome=(nome or nome_campeonato(modalidade, genero, naipe)),
        pontos_por_partida=pontos_por_partida,
    )
    s.add(camp)
    s.flush()
    return camp


def listar_campeonatos(s: Session, ano: int | None = None) -> list[Campeonato]:
    q = select(Campeonato).order_by(Campeonato.ano.desc(), Campeonato.nome)
    if ano is not None:
        q = q.where(Campeonato.ano == ano)
    return list(s.scalars(q))


def anos_disponiveis(s: Session) -> list[int]:
    return list(s.scalars(select(Campeonato.ano).distinct().order_by(Campeonato.ano.desc())))


# ------------------------------------------------------------------- grupos
def criar_grupo(s: Session, campeonato_id: int, nome: str) -> Grupo:
    nome = nome.strip().upper()
    if not nome:
        raise ErroRegra("Informe o nome do grupo (ex.: A).")
    existe = s.scalar(
        select(Grupo).where(Grupo.campeonato_id == campeonato_id, Grupo.nome == nome)
    )
    if existe:
        raise ErroRegra(f"O grupo {nome} já existe neste campeonato.")
    g = Grupo(campeonato_id=campeonato_id, nome=nome)
    s.add(g)
    s.flush()
    return g


def grupos_do_campeonato(s: Session, campeonato_id: int) -> list[Grupo]:
    return list(
        s.scalars(
            select(Grupo)
            .where(Grupo.campeonato_id == campeonato_id)
            .order_by(Grupo.nome)
        )
    )


# ------------------------------------------------------------------ equipes
def criar_equipe(
    s: Session,
    campeonato_id: int,
    atleta_ids: list[int],
    nome: str | None = None,
    grupo_id: int | None = None,
) -> Equipe:
    """
    Cria uma equipe (dupla ou individual) e vincula os atletas.

    Valida contra o DOMÍNIO quantos atletas a modalidade aceita: individual
    = 1, duplas = 2. Essa checagem existe porque a alternativa (deixar
    cadastrar uma "dupla" de 1 pessoa) contamina a classificação depois, e
    é caro de descobrir só na hora do jogo.
    """
    camp = s.get(Campeonato, campeonato_id)
    if camp is None:
        raise ErroRegra("Campeonato não encontrado.")

    modalidade = Modalidade(camp.modalidade)
    atleta_ids = [i for i in dict.fromkeys(atleta_ids)]  # remove repetidos, mantém ordem
    if len(atleta_ids) != modalidade.qtd_atletas:
        raise ErroRegra(
            f"{modalidade.extenso} exige {modalidade.qtd_atletas} atleta(s); "
            f"você informou {len(atleta_ids)}."
        )

    atletas = [s.get(Atleta, i) for i in atleta_ids]
    if any(a is None for a in atletas):
        raise ErroRegra("Um dos atletas não foi encontrado.")

    # Sexo tem que bater com o gênero do campeonato — senão um atleta cai no
    # naipe errado e ninguém percebe até a tabela sair torta.
    for a in atletas:
        if a.sexo != camp.genero:
            raise ErroRegra(
                f"{a.nome} é do sexo '{a.sexo}', mas o campeonato é "
                f"{Genero(camp.genero).extenso}."
            )

    nome_final = nome or " / ".join(a.nome for a in atletas)  # type: ignore[union-attr]
    eq = Equipe(campeonato_id=campeonato_id, nome=nome_final, grupo_id=grupo_id)
    s.add(eq)
    s.flush()
    for aid in atleta_ids:
        s.add(EquipeAtleta(equipe_id=eq.id, atleta_id=aid))
    s.flush()
    return eq


def definir_grupo_da_equipe(s: Session, equipe_id: int, grupo_id: int | None) -> None:
    eq = s.get(Equipe, equipe_id)
    if eq is None:
        raise ErroRegra("Equipe não encontrada.")
    if grupo_id is not None:
        g = s.get(Grupo, grupo_id)
        if g is None or g.campeonato_id != eq.campeonato_id:
            raise ErroRegra("Grupo inválido para este campeonato.")
    eq.grupo_id = grupo_id


def equipes_do_campeonato(
    s: Session, campeonato_id: int, grupo_id: int | None = "todos"  # type: ignore[assignment]
) -> list[Equipe]:
    """Equipes de um campeonato. `grupo_id=None` filtra as SEM grupo."""
    q = (
        select(Equipe)
        .where(Equipe.campeonato_id == campeonato_id)
        .options(selectinload(Equipe.membros).selectinload(EquipeAtleta.atleta))
        .order_by(Equipe.nome)
    )
    if grupo_id != "todos":
        q = q.where(Equipe.grupo_id == grupo_id)
    return list(s.scalars(q))


def equipes_do_atleta(s: Session, atleta_id: int) -> list[Equipe]:
    """Todas as equipes em que um atleta joga (usado no 'Meus Jogos')."""
    return list(
        s.scalars(
            select(Equipe)
            .join(EquipeAtleta, EquipeAtleta.equipe_id == Equipe.id)
            .where(EquipeAtleta.atleta_id == atleta_id)
        )
    )
