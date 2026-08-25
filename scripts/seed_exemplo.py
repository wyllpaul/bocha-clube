#!/usr/bin/env python3
"""
Semente de dados de EXEMPLO — para o painel não abrir vazio e para servir de
demonstração ponta a ponta.

Cria um campeonato 'Duplas Masculino Prata' com o Grupo A completo (4 duplas,
turno único = 6 jogos) e placares ESCOLHIDOS para serem consistentes: os
números da classificação resultante são conferidos por tests/test_seed.py.
Não são os placares reais da foto do clube (a planilha só traz os totais
agregados, dos quais não dá para reconstruir jogo a jogo) — são um exemplo
íntegro, rotulado como tal.

Também cria:
  * um admin de exemplo (admin / admin123) se não houver admin;
  * um login de atleta (gilson / bocha123) ligado à primeira dupla, para
    você testar o fluxo de "atleta informa placar".

⚠️ Use só em banco de teste. Em produção, cadastre pela tela.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from bocha.db.models import Campeonato, Usuario
from bocha.domain import Genero, Modalidade, Naipe, Papel
from bocha.services import auth, campeonatos as C, jogos as J

# Placares do Grupo A. Cada tupla é (idx_casa, idx_visitante, [(p1c,p1v),(p2c,p2v)]).
# Turno único entre 4 duplas (A0..A3). Conferidos à mão em test_seed.py.
_JOGOS_GRUPO_A = [
    (0, 1, [(12, 8), (12, 9)]),    # A0 vence 2x0
    (0, 2, [(12, 10), (10, 12)]),  # empate 1x1
    (0, 3, [(12, 6), (12, 7)]),    # A0 vence 2x0
    (1, 2, [(12, 11), (12, 10)]),  # A1 vence 2x0
    (1, 3, [(8, 12), (12, 10)]),   # empate 1x1
    (2, 3, [(12, 9), (12, 8)]),    # A2 vence 2x0
]

_DUPLAS = [
    ("Gilson S.", "Poleza"),
    ("Joel Z.", "Luiz Marques"),
    ("Brunno M.", "Rogério P."),
    ("Flávio M.", "Jefferson"),
]


def semear(s: Session) -> str:
    linhas = []

    # admin de exemplo (só se não houver nenhum)
    if auth.garantir_admin_inicial(s, "admin", "admin123"):
        linhas.append("admin criado: admin / admin123")
    admin = s.scalar(select(Usuario).where(Usuario.papel == Papel.ADMIN.value))

    # evita duplicar se rodar duas vezes
    ja = s.scalar(
        select(func.count()).select_from(Campeonato).where(
            Campeonato.ano == 2026,
            Campeonato.genero == "M",
            Campeonato.modalidade == "duplas",
            Campeonato.naipe == "prata",
        )
    )
    if ja:
        return "Campeonato de exemplo já existe — nada a fazer.\n" + "\n".join(linhas)

    camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.DUPLAS, Naipe.PRATA)
    grupo = C.criar_grupo(s, camp.id, "A")

    equipes = []
    for a_nome, b_nome in _DUPLAS:
        a = C.criar_atleta(s, a_nome, "M")
        b = C.criar_atleta(s, b_nome, "M")
        eq = C.criar_equipe(s, camp.id, [a.id, b.id], grupo_id=grupo.id)
        equipes.append((eq, a, b))
    linhas.append(f"campeonato: {camp.nome} · grupo A com {len(equipes)} duplas")

    # login de atleta de exemplo (Gilson, da primeira dupla)
    gilson = equipes[0][1]
    if gilson.usuario is None:
        auth.criar_usuario(s, "gilson", "bocha123", Papel.ATLETA, atleta_id=gilson.id)
        linhas.append("login de atleta criado: gilson / bocha123")

    for i, j, partidas in _JOGOS_GRUPO_A:
        jogo = J.agendar_jogo(s, camp.id, equipes[i][0].id, equipes[j][0].id, grupo_id=grupo.id)
        # lançado pelo admin -> já confirmado (conta na classificação)
        J.informar_placar(s, jogo.id, partidas, admin)
    linhas.append(f"{len(_JOGOS_GRUPO_A)} jogos lançados e confirmados")

    return "\n".join(linhas)


if __name__ == "__main__":
    from bocha.db.session import criar_schema, sessao

    criar_schema()
    with sessao() as s:
        print(semear(s))
