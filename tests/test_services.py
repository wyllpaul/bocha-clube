"""
Testes dos serviços — auth, regras de equipe e o fluxo de placar.

Usa um SQLite temporário por teste, criado ANTES de importar qualquer coisa
que abra o engine (a URL do banco é lida na importação de config/session).
"""

import importlib
import os
import sys

import pytest


@pytest.fixture()
def db(tmp_path, monkeypatch):
    """Banco SQLite isolado por teste, com os módulos recarregados."""
    url = f"sqlite:///{tmp_path / 't.db'}"
    monkeypatch.setenv("BOCHA_DB_URL", url)
    # remove módulos que capturaram a URL antiga na importação
    for m in list(sys.modules):
        if m.startswith("bocha"):
            del sys.modules[m]
    from bocha.db.session import criar_schema, sessao  # noqa: E402
    criar_schema()
    return sessao


def _admin(sessao):
    from bocha.services import auth
    with sessao() as s:
        u = auth.garantir_admin_inicial(s, "admin", "admin123")
        return u.id


def test_hash_de_senha_nao_guarda_texto(db):
    from bocha.db.models import Usuario
    from bocha.services import auth
    with db() as s:
        u = auth.criar_usuario(s, "joao", "segredo1", atleta_id=None)
        assert "segredo1" not in u.senha_hash
        assert auth.conferir_senha(u, "segredo1")
        assert not auth.conferir_senha(u, "errada")


def test_login_duplicado_recusado(db):
    from bocha.services import auth
    from bocha.services.auth import ErroAuth
    with db() as s:
        auth.criar_usuario(s, "ana", "senha1")
        with pytest.raises(ErroAuth):
            auth.criar_usuario(s, "ANA", "outra1")  # mesmo login, outra caixa


def test_duplas_exige_dois_atletas(db):
    from bocha.domain import Genero, Modalidade, Naipe
    from bocha.services import campeonatos as C
    from bocha.services.campeonatos import ErroRegra
    with db() as s:
        camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.DUPLAS, Naipe.PRATA)
        a = C.criar_atleta(s, "Só Um", "M")
        with pytest.raises(ErroRegra):
            C.criar_equipe(s, camp.id, [a.id])  # dupla com 1 atleta


def test_sexo_precisa_bater_com_genero(db):
    from bocha.domain import Genero, Modalidade, Naipe
    from bocha.services import campeonatos as C
    from bocha.services.campeonatos import ErroRegra
    with db() as s:
        camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.INDIVIDUAL, Naipe.OURO)
        mulher = C.criar_atleta(s, "Maria", "F")
        with pytest.raises(ErroRegra):
            C.criar_equipe(s, camp.id, [mulher.id])


def test_admin_lanca_placar_ja_confirmado(db):
    from bocha.domain import Genero, Modalidade, Naipe, StatusJogo
    from bocha.db.models import Usuario
    from bocha.services import auth, campeonatos as C, jogos as J
    admin_id = _admin(db)
    with db() as s:
        admin = s.get(Usuario, admin_id)
        camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.DUPLAS, Naipe.PRATA)
        g = C.criar_grupo(s, camp.id, "A")
        at = [C.criar_atleta(s, f"A{i}", "M") for i in range(4)]
        e1 = C.criar_equipe(s, camp.id, [at[0].id, at[1].id], grupo_id=g.id)
        e2 = C.criar_equipe(s, camp.id, [at[2].id, at[3].id], grupo_id=g.id)
        j = J.agendar_jogo(s, camp.id, e1.id, e2.id, grupo_id=g.id)
        J.informar_placar(s, j.id, [(12, 8), (12, 9)], admin)
        assert j.status == StatusJogo.CONFIRMADO.value


def test_atleta_lanca_fica_aguardando_e_adversario_confirma(db):
    """O fluxo que motiva o projeto: atleta informa, adversário confirma."""
    from bocha.domain import Genero, Modalidade, Naipe, Papel, StatusJogo
    from bocha.db.models import Usuario
    from bocha.services import auth, campeonatos as C, jogos as J
    from bocha.services.campeonatos import ErroRegra
    with db() as s:
        camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.DUPLAS, Naipe.PRATA)
        g = C.criar_grupo(s, camp.id, "A")
        at = [C.criar_atleta(s, f"A{i}", "M") for i in range(4)]
        e1 = C.criar_equipe(s, camp.id, [at[0].id, at[1].id], grupo_id=g.id)
        e2 = C.criar_equipe(s, camp.id, [at[2].id, at[3].id], grupo_id=g.id)
        u1 = auth.criar_usuario(s, "a0", "senha1", Papel.ATLETA, atleta_id=at[0].id)
        u2 = auth.criar_usuario(s, "a2", "senha1", Papel.ATLETA, atleta_id=at[2].id)
        j = J.agendar_jogo(s, camp.id, e1.id, e2.id, grupo_id=g.id)

        # atleta da casa informa -> aguardando
        J.informar_placar(s, j.id, [(12, 8), (12, 9)], u1)
        assert j.status == StatusJogo.AGUARDANDO.value

        # quem informou não pode confirmar
        with pytest.raises(ErroRegra):
            J.confirmar_placar(s, j.id, u1)

        # adversário confirma -> confirmado
        J.confirmar_placar(s, j.id, u2)
        assert j.status == StatusJogo.CONFIRMADO.value


def test_atleta_nao_informa_jogo_alheio(db):
    from bocha.domain import Genero, Modalidade, Naipe, Papel
    from bocha.services import auth, campeonatos as C, jogos as J
    from bocha.services.campeonatos import ErroRegra
    with db() as s:
        camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.DUPLAS, Naipe.PRATA)
        g = C.criar_grupo(s, camp.id, "A")
        at = [C.criar_atleta(s, f"A{i}", "M") for i in range(6)]
        e1 = C.criar_equipe(s, camp.id, [at[0].id, at[1].id], grupo_id=g.id)
        e2 = C.criar_equipe(s, camp.id, [at[2].id, at[3].id], grupo_id=g.id)
        e3 = C.criar_equipe(s, camp.id, [at[4].id, at[5].id], grupo_id=g.id)
        forasteiro = auth.criar_usuario(s, "estranho", "senha1", Papel.ATLETA, atleta_id=at[4].id)
        j = J.agendar_jogo(s, camp.id, e1.id, e2.id, grupo_id=g.id)  # e3 não joga
        with pytest.raises(ErroRegra):
            J.informar_placar(s, j.id, [(12, 8), (12, 9)], forasteiro)


def test_placar_nao_confirmado_nao_conta_na_classificacao(db):
    from bocha.domain import Genero, Modalidade, Naipe, Papel
    from bocha.services import auth, campeonatos as C, jogos as J, classificacao as K
    with db() as s:
        camp = C.criar_campeonato(s, 2026, Genero.MASCULINO, Modalidade.DUPLAS, Naipe.PRATA)
        g = C.criar_grupo(s, camp.id, "A")
        at = [C.criar_atleta(s, f"A{i}", "M") for i in range(4)]
        e1 = C.criar_equipe(s, camp.id, [at[0].id, at[1].id], grupo_id=g.id)
        e2 = C.criar_equipe(s, camp.id, [at[2].id, at[3].id], grupo_id=g.id)
        u1 = auth.criar_usuario(s, "a0", "senha1", Papel.ATLETA, atleta_id=at[0].id)
        j = J.agendar_jogo(s, camp.id, e1.id, e2.id, grupo_id=g.id)
        J.informar_placar(s, j.id, [(12, 8), (12, 9)], u1)  # fica aguardando
        df = K.tabela_do_grupo(s, camp.id, g.id)
        assert df["JOG"].sum() == 0  # nada confirmado -> ninguém jogou (na tabela)
