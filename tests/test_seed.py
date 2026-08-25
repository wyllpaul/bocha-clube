"""
Teste do seed de exemplo.

Garante que o campeonato semeado produz EXATAMENTE a classificação
calculada à mão em scripts/seed_exemplo.py. Se alguém mexer nos placares do
seed ou na regra de pontuação, isto acusa.
"""

import sys

import pytest


@pytest.fixture()
def db(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 't.db'}"
    monkeypatch.setenv("BOCHA_DB_URL", url)
    for m in list(sys.modules):
        if m.startswith("bocha"):
            del sys.modules[m]
    from bocha.db.session import criar_schema, sessao
    criar_schema()
    return sessao


def test_seed_produz_classificacao_esperada(db):
    from seed_exemplo import semear
    from bocha.services import campeonatos as C, classificacao as K

    with db() as s:
        semear(s)
        camp = C.listar_campeonatos(s)[0]
        g = C.grupos_do_campeonato(s, camp.id)[0]
        df = K.tabela_do_grupo(s, camp.id, g.id)

    esperado = {
        "Gilson S. / Poleza":     dict(PTS=5, TOTAL=18, JOG=3),
        "Brunno M. / Rogério P.": dict(PTS=3, TOTAL=4,  JOG=3),
        "Joel Z. / Luiz Marques": dict(PTS=3, TOTAL=-6, JOG=3),
        "Flávio M. / Jefferson":  dict(PTS=1, TOTAL=-16, JOG=3),
    }
    linhas = {r["Equipe"]: r for _, r in df.iterrows()}
    for nome, vals in esperado.items():
        for col, v in vals.items():
            assert linhas[nome][col] == v, f"{nome}.{col}: {linhas[nome][col]} != {v}"

    # ordem: desempate por TOTAL coloca Brunno acima de Joel (mesmos 3 PTS)
    assert list(df["Equipe"]) == list(esperado)


def test_arquivos_do_projeto_tem_nome_ascii():
    """
    Nome de arquivo com acento/emoji quebra ao descompactar no Windows.
    A navegação usa rótulos no código; os arquivos ficam ASCII de propósito.
    """
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[1]
    for p in raiz.rglob("*.py"):
        assert p.name.isascii(), f"nome não-ASCII: {p}"
