# ADR 0001 — Stack: Streamlit + SQLAlchemy + SQLite/Neon

- **Status:** aceito
- **Data:** 2026-08
- **Contexto do pedido:** Python 3.12, Postgres no Neon, Streamlit no front,
  GitHub. E o pedido explícito de **imitar a arquitetura do projeto de
  corridas do clube**, porque haverá um portal com um botão para cada
  sistema — todos devem ter a mesma forma por dentro.

## Decisão

Repetir a stack e a arquitetura em 4 camadas do projeto de corridas:

- **Streamlit** para toda a interface.
- **SQLAlchemy 2.0** como camada de dados.
- **SQLite** em desenvolvimento, **Postgres (Neon)** em produção — a mesma
  base de código, trocando só `BOCHA_DB_URL`.
- **pandas** para as tabelas.
- **Python 3.12**, `src/`-layout, testes com pytest.

## Por quê

- **Consistência entre os sistemas do clube.** O portal futuro fica trivial
  se corridas e bocha têm o mesmo esqueleto: mesma forma de configurar,
  mesmo jeito de rodar, mesma documentação. Manutenção vira uma habilidade
  só.
- **Streamlit** entrega um painel inteiro em Python — sem JS, CSS ou build.
  Para um clube, o custo/benefício é imbatível.
- **SQLAlchemy** deixa o mesmo código rodar em SQLite (dev, backup = copiar
  um arquivo) e Postgres (prod, acesso concorrente). A troca é uma variável
  de ambiente.
- **Neon** é Postgres gerenciado com plano free; hiberna, o que tratamos em
  `session.py`.

## Alternativas consideradas

- **FastAPI + React:** mais poderoso e mais bonito, mas ~2× o trabalho e uma
  stack a mais para o clube manter. Rejeitado por escopo.
- **Só planilha / Google Sheets:** é o que existe hoje; não resolve o
  auto-lançamento por atleta nem o cálculo confiável.
- **Postgres também no dev:** rejeitado — atrito diário sem ganho; o
  SQLAlchemy já garante que o que roda em SQLite roda no Postgres.

## Consequências

- Concorrência de escrita alta não combina com SQLite; a saída (documentada)
  é apontar `BOCHA_DB_URL` para o Neon. Para um clube, o volume é baixo.
- Migração de schema começa **manual** (`scripts/migrar.py`). Se as mudanças
  ficarem frequentes, adotar **Alembic** — a troca é localizada e não afeta
  as demais camadas.
