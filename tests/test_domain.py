"""
Testes do domínio — as regras de pontuação, sem banco.

Cada teste amarra uma afirmação de docs/03-PONTUACAO.md. Se alguém mudar um
peso ou a ordem de desempate por engano, um destes quebra.
"""

from bocha.domain import (
    LinhaClassificacao, PlacarPartida, PONTOS_EMPATE, PONTOS_VITORIA,
    consolidar, ordenar_classificacao,
)


def test_consolidar_vitoria_2x0():
    r = consolidar([PlacarPartida(12, 8), PlacarPartida(12, 9)])
    assert (r.partidas_casa, r.partidas_visitante) == (2, 0)
    assert (r.pontos_casa, r.pontos_visitante) == (24, 17)
    assert r.casa_venceu and not r.houve_empate


def test_consolidar_empate_1x1():
    r = consolidar([PlacarPartida(12, 10), PlacarPartida(10, 12)])
    assert (r.partidas_casa, r.partidas_visitante) == (1, 1)
    assert r.houve_empate


def test_vitoria_vale_dois_empate_vale_um():
    """A regra central lida da planilha: 2x0 = 2 pts, 1x1 = 1 pt."""
    vit = LinhaClassificacao(equipe_id=1)
    vit.adicionar_jogo(consolidar([PlacarPartida(12, 0), PlacarPartida(12, 0)]), sou_casa=True)
    assert vit.pontos == PONTOS_VITORIA == 2
    assert vit.vitorias_2x0 == 1

    emp = LinhaClassificacao(equipe_id=2)
    emp.adicionar_jogo(consolidar([PlacarPartida(12, 0), PlacarPartida(0, 12)]), sou_casa=True)
    assert emp.pontos == PONTOS_EMPATE == 1
    assert emp.empates_1x1 == 1


def test_saldo_e_total():
    l = LinhaClassificacao(equipe_id=1)
    l.adicionar_jogo(consolidar([PlacarPartida(12, 8), PlacarPartida(9, 12)]), sou_casa=True)
    assert l.saldo_pro == 21 and l.saldo_contra == 20
    assert l.total == 1


def test_lado_visitante_inverte_saldo():
    """Do lado visitante, o 'pró' vira o placar do visitante."""
    l = LinhaClassificacao(equipe_id=2)
    l.adicionar_jogo(consolidar([PlacarPartida(12, 8), PlacarPartida(9, 12)]), sou_casa=False)
    assert l.saldo_pro == 20 and l.saldo_contra == 21


def test_desempate_por_saldo():
    """Empate em PTS -> desempata por TOTAL (confirmado na planilha)."""
    a = LinhaClassificacao(equipe_id=1, pontos=3, saldo_pro=30, saldo_contra=25)  # total 5
    b = LinhaClassificacao(equipe_id=2, pontos=3, saldo_pro=30, saldo_contra=35)  # total -5
    ordenado = ordenar_classificacao([b, a])
    assert [l.equipe_id for l in ordenado] == [1, 2]


def test_partida_empatada_nao_da_set_a_ninguem():
    r = consolidar([PlacarPartida(12, 12), PlacarPartida(12, 8)])
    assert (r.partidas_casa, r.partidas_visitante) == (1, 0)
