"""
Esquema do banco (SQLAlchemy 2.0, tipado).

Roda igual em SQLite (dev / primeiro ano) e Postgres (Neon, quando escalar).
Nenhuma feature exclusiva de um dos dois é usada.

    campeonato 1 --- N grupo
    campeonato 1 --- N equipe        (a equipe pertence a UM campeonato)
    equipe     1 --- N equipe_atleta N --- 1 atleta   (1 atleta p/ individual, 2 p/ duplas)
    grupo      1 --- N equipe
    jogo       N --- 1 campeonato     (casa e visitante são equipes)
    jogo       1 --- N partida        (as 2 partidas "até 12 pontos")
    jogo       1 --- N evento_placar  (quem informou/confirmou — auditoria)
    usuario    1 --- 0..1 atleta      (login do atleta; admin não precisa de atleta)

Por que os placares ficam numa tabela `partida` filha, e não em 4 colunas
no `jogo`: o número de partidas é DADO, não regra de código. Hoje são 2 até
12; uma final pode ser melhor de 3, ou até 15. Guardando cada partida como
linha, um formato novo não exige alterar o schema — e o cálculo em
domain.consolidar() já recebe uma lista de tamanho qualquer.
"""

from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Time,
    UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Atleta(Base):
    """A PESSOA. Existe independentemente de ter login ou de qual equipe joga.

    Separar atleta de equipe (em vez de digitar o nome dentro da dupla) é o
    que permite ver a história de uma pessoa entre campeonatos e naipes
    diferentes — e é o que o clube não consegue hoje na planilha.
    """

    __tablename__ = "atleta"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), index=True)
    # 'M'/'F'. Guardado no atleta porque define de quais campeonatos ele pode
    # participar (o naipe feminino/masculino é do atleta, não do jogo).
    sexo: Mapped[str] = mapped_column(String(1), index=True)
    apelido: Mapped[str | None] = mapped_column(String(60), nullable=True)
    telefone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    usuario: Mapped["Usuario | None"] = relationship(back_populates="atleta")
    equipes: Mapped[list["EquipeAtleta"]] = relationship(back_populates="atleta")


class Usuario(Base):
    """
    Um login. Dois papéis: 'atleta' e 'admin' (o funcionário).

    A regra de negócio central mora aqui: cada atleta pode ter um login para
    informar o próprio placar; o admin informa qualquer um e administra tudo.
    O vínculo `atleta_id` é o que liga o login à pessoa — um admin puro pode
    não ter atleta associado.

    A senha NÃO é guardada. Guardamos o hash PBKDF2 e o salt (ver
    services/auth.py e ADR 0003).
    """

    __tablename__ = "usuario"
    __table_args__ = (UniqueConstraint("login", name="uq_usuario_login"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(60), index=True)
    senha_hash: Mapped[str] = mapped_column(String(200))
    senha_salt: Mapped[str] = mapped_column(String(64))
    papel: Mapped[str] = mapped_column(String(20), default="atleta", index=True)
    # NULL para admin sem vínculo com atleta. SET NULL ao apagar o atleta:
    # apagar a pessoa não deve destruir silenciosamente o histórico de login.
    atleta_id: Mapped[int | None] = mapped_column(
        ForeignKey("atleta.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    atleta: Mapped[Atleta | None] = relationship(back_populates="usuario")


class Campeonato(Base):
    """
    Um campeonato = Gênero x Modalidade x Naipe, num ano.

    Ex.: 'Duplas Masculino Prata 2026'. A restrição única impede criar dois
    campeonatos iguais no mesmo ano por engano — o que duplicaria a
    classificação.
    """

    __tablename__ = "campeonato"
    __table_args__ = (
        UniqueConstraint(
            "ano", "genero", "modalidade", "naipe", name="uq_campeonato"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ano: Mapped[int] = mapped_column(Integer, index=True)
    genero: Mapped[str] = mapped_column(String(1))          # 'M'/'F'
    modalidade: Mapped[str] = mapped_column(String(20))     # individual/duplas
    naipe: Mapped[str] = mapped_column(String(10))          # ouro/prata/bronze
    # Nome de exibição. Preenchido a partir dos três acima, mas guardado para
    # permitir um rótulo customizado ("Duplas Masc. Prata - Torneio de Verão").
    nome: Mapped[str] = mapped_column(String(120))
    # Pontos-alvo da partida deste campeonato. Padrão 12 (domain), mas por
    # campeonato para não cravar exceção no código se um torneio jogar até 15.
    pontos_por_partida: Mapped[int] = mapped_column(Integer, default=12)
    encerrado: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    grupos: Mapped[list["Grupo"]] = relationship(
        back_populates="campeonato", cascade="all, delete-orphan"
    )
    equipes: Mapped[list["Equipe"]] = relationship(
        back_populates="campeonato", cascade="all, delete-orphan"
    )
    jogos: Mapped[list["Jogo"]] = relationship(
        back_populates="campeonato", cascade="all, delete-orphan"
    )


class Grupo(Base):
    """Grupo A/B/C/D dentro de um campeonato (fase de grupos)."""

    __tablename__ = "grupo"
    __table_args__ = (
        UniqueConstraint("campeonato_id", "nome", name="uq_grupo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    campeonato_id: Mapped[int] = mapped_column(
        ForeignKey("campeonato.id", ondelete="CASCADE"), index=True
    )
    nome: Mapped[str] = mapped_column(String(10))  # 'A', 'B', ...

    campeonato: Mapped[Campeonato] = relationship(back_populates="grupos")
    equipes: Mapped[list["Equipe"]] = relationship(back_populates="grupo")


class Equipe(Base):
    """
    Uma equipe inscrita num campeonato (uma dupla, ou um atleta no individual).

    `nome` é o rótulo de exibição ('GILSON S. / POLEZA'); os atletas de
    verdade vêm por `EquipeAtleta`. Guardamos o nome mesmo tendo os atletas
    porque a planilha do clube usa abreviações próprias que nem sempre batem
    com o nome completo cadastrado.
    """

    __tablename__ = "equipe"

    id: Mapped[int] = mapped_column(primary_key=True)
    campeonato_id: Mapped[int] = mapped_column(
        ForeignKey("campeonato.id", ondelete="CASCADE"), index=True
    )
    # NULL enquanto a equipe não foi sorteada num grupo.
    grupo_id: Mapped[int | None] = mapped_column(
        ForeignKey("grupo.id", ondelete="SET NULL"), nullable=True, index=True
    )
    nome: Mapped[str] = mapped_column(String(120))
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    campeonato: Mapped[Campeonato] = relationship(back_populates="equipes")
    grupo: Mapped[Grupo | None] = relationship(back_populates="equipes")
    membros: Mapped[list["EquipeAtleta"]] = relationship(
        back_populates="equipe", cascade="all, delete-orphan"
    )


class EquipeAtleta(Base):
    """Liga atletas a uma equipe. 1 linha (individual) ou 2 (duplas)."""

    __tablename__ = "equipe_atleta"
    __table_args__ = (
        UniqueConstraint("equipe_id", "atleta_id", name="uq_equipe_atleta"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    equipe_id: Mapped[int] = mapped_column(
        ForeignKey("equipe.id", ondelete="CASCADE"), index=True
    )
    atleta_id: Mapped[int] = mapped_column(
        ForeignKey("atleta.id", ondelete="CASCADE"), index=True
    )

    equipe: Mapped[Equipe] = relationship(back_populates="membros")
    atleta: Mapped[Atleta] = relationship(back_populates="equipes")


class Jogo(Base):
    """
    Um jogo entre duas equipes.

    O `status` (agendado / aguardando_confirmacao / confirmado) é o que faz
    o auto-lançamento funcionar: só jogo CONFIRMADO conta na classificação.
    Os campos `*_por_id` registram QUEM informou e QUEM confirmou — sem isso
    não há como cobrar responsabilidade de um placar auto-lançado.
    """

    __tablename__ = "jogo"

    id: Mapped[int] = mapped_column(primary_key=True)
    campeonato_id: Mapped[int] = mapped_column(
        ForeignKey("campeonato.id", ondelete="CASCADE"), index=True
    )
    # NULL para jogos que não são de fase de grupos (final, disputa de 3º...).
    grupo_id: Mapped[int | None] = mapped_column(
        ForeignKey("grupo.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # 'grupo' (conta na classificação do grupo) | 'final' | 'semi' | ...
    fase: Mapped[str] = mapped_column(String(20), default="grupo", index=True)

    equipe_casa_id: Mapped[int] = mapped_column(
        ForeignKey("equipe.id", ondelete="CASCADE"), index=True
    )
    equipe_visitante_id: Mapped[int] = mapped_column(
        ForeignKey("equipe.id", ondelete="CASCADE"), index=True
    )

    data: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    hora: Mapped[time | None] = mapped_column(Time, nullable=True)

    status: Mapped[str] = mapped_column(
        String(30), default="agendado", index=True
    )

    # auditoria mínima de responsabilidade pelo placar
    informado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="SET NULL"), nullable=True
    )
    informado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="SET NULL"), nullable=True
    )
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    observacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    campeonato: Mapped[Campeonato] = relationship(back_populates="jogos")
    partidas: Mapped[list["Partida"]] = relationship(
        back_populates="jogo",
        cascade="all, delete-orphan",
        order_by="Partida.numero",
    )
    eventos: Mapped[list["EventoPlacar"]] = relationship(
        back_populates="jogo", cascade="all, delete-orphan"
    )


class Partida(Base):
    """Uma partida (um dos games até 12 pontos) de um jogo."""

    __tablename__ = "partida"
    __table_args__ = (
        UniqueConstraint("jogo_id", "numero", name="uq_partida"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    jogo_id: Mapped[int] = mapped_column(
        ForeignKey("jogo.id", ondelete="CASCADE"), index=True
    )
    numero: Mapped[int] = mapped_column(Integer)  # 1, 2, ...
    pontos_casa: Mapped[int] = mapped_column(Integer)
    pontos_visitante: Mapped[int] = mapped_column(Integer)

    jogo: Mapped[Jogo] = relationship(back_populates="partidas")


class EventoPlacar(Base):
    """
    Trilha de auditoria do placar: quem fez o quê, quando.

    Existe por causa do auto-lançamento: quando o resultado não vem mais do
    funcionário, é preciso saber quem digitou e quem confirmou cada jogo —
    para resolver disputa sem depender da memória de ninguém. É só
    acréscimo: nunca apagamos evento, mesmo se o placar for corrigido.
    """

    __tablename__ = "evento_placar"

    id: Mapped[int] = mapped_column(primary_key=True)
    jogo_id: Mapped[int] = mapped_column(
        ForeignKey("jogo.id", ondelete="CASCADE"), index=True
    )
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="SET NULL"), nullable=True
    )
    # 'informou' | 'confirmou' | 'corrigiu' | 'reabriu'
    acao: Mapped[str] = mapped_column(String(20))
    # placar em texto legível, ex.: '12-8, 10-12' — para reconstruir o
    # histórico sem precisar de outra tabela de versões.
    detalhe: Mapped[str | None] = mapped_column(String(200), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    jogo: Mapped[Jogo] = relationship(back_populates="eventos")
