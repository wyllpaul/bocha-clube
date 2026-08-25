# 01 — Arquitetura

## A ideia em uma frase

**Quatro camadas, dependência só para dentro.** A UI depende dos serviços,
os serviços dependem do domínio, o domínio não depende de ninguém. É a mesma
arquitetura do projeto de corridas do clube, de propósito: quando existir o
portal com um botão por sistema, todos terão a mesma forma por dentro.

```
┌─────────────────────────────────────────────────────────────┐
│  ui/  (Streamlit)          ← descartável, só desenha        │
├─────────────────────────────────────────────────────────────┤
│  services/  auth · campeonatos · jogos · classificacao      │
├─────────────────────────────────────────────────────────────┤
│  db/ (models + session)     ← objeto ↔ SQL                  │
├─────────────────────────────────────────────────────────────┤
│  domain.py + config.py      ← Python puro, zero dependência │
└─────────────────────────────────────────────────────────────┘
```

Regra que vale defender em revisão de código:

> **A UI nunca escreve SQL e nunca calcula pontuação.** Se uma tela precisa
> de um número, esse número nasce como função em `services/` (ou como regra
> em `domain.py`). Assim 90% da manutenção acontece em Python puro e
> testável, e trocar o Streamlit por outra coisa não toca no cálculo.

## Estrutura

```
src/bocha/
├── domain.py            # regras de pontuação puras (enums + cálculo). O contrato.
├── config.py            # variáveis de ambiente (secrets → env → default)
├── db/
│   ├── models.py        # esquema SQLAlchemy 2.0 (tipado)
│   └── session.py       # engine + sessao(); trata a hibernação do Neon
├── services/
│   ├── auth.py          # hash de senha, login, papéis
│   ├── campeonatos.py   # campeonatos, grupos, atletas, equipes
│   ├── jogos.py         # agendar, informar placar, confirmar (regra central)
│   └── classificacao.py # monta a tabela lendo só jogos confirmados
└── ui/                  # Streamlit
    ├── app.py           #   navegação (muda conforme o papel de quem loga)
    ├── _comum.py        #   login por usuário, preparo do banco
    └── paginas/         #   nomes ASCII de propósito (ver abaixo)

scripts/
├── cli.py               # bootstrap (init, criar-admin) e relatórios
├── seed_exemplo.py      # dados de exemplo consistentes (conferidos por teste)
└── migrar.py            # adiciona colunas em banco existente (sem Alembic ainda)

tests/                   # pytest: domínio, serviços, seed e nomes de arquivo
docs/                    # ⬅️ leia isto antes de dar manutenção
```

## Fluxo de um placar auto-lançado

```
Atleta abre "Meus Jogos"
 │  ui/paginas/meus_jogos.py  → só desenha o formulário
 ▼
services/jogos.informar_placar(jogo, partidas, usuario)
 │  1. usuario_pode_informar?      → admin OU atleta do jogo (senão erro)
 │  2. valida partidas             → sem empate, sem negativo
 │  3. grava Partidas (pela relação, não por FK solta)
 │  4. status: admin → CONFIRMADO ; atleta → AGUARDANDO
 │  5. registra EventoPlacar (quem/quando/placar)
 ▼
Adversário abre "Meus Jogos" → confirmar_placar(jogo, usuario)
 │  exige: ser da equipe adversária e não ter sido quem informou
 │  status → CONFIRMADO
 ▼
services/classificacao.tabela_do_grupo()  ← lê SÓ status CONFIRMADO
 ▼
domain.LinhaClassificacao (cálculo puro) → DataFrame → tela
```

## Por que cada escolha (resumo; detalhes em `docs/adr/`)

| Escolha | Por quê | Alternativa descartada |
|---|---|---|
| **Streamlit** | Painel inteiro em Python; zero JS/CSS/build | FastAPI+React (dobro do trabalho) |
| **SQLAlchemy 2.0** | Mesmo código em SQLite e Postgres | SQL na mão |
| **SQLite no dev, Neon em prod** | Backup é copiar 1 arquivo; troca é uma variável | Postgres já no dev (complexidade à toa) |
| **Placar em tabela `partida` filha** | Nº de partidas é dado, não código | 4 colunas fixas no jogo (trava o formato) |
| **PBKDF2 do hashlib** | Zero dependência nova; suficiente p/ clube | bcrypt/argon2 (dependência extra — ver ADR 0003) |
| **Confirmação pelo adversário** | Torna o auto-lançamento confiável | Confiar no lançamento unilateral |

## A decisão dos nomes de arquivo

As páginas ficam em `ui/paginas/` com **nomes ASCII**, e a navegação é
declarada em `app.py` com `st.navigation`. O caminho mágico do Streamlit
(pasta `pages/`) monta o menu a partir do nome do arquivo, o que forçaria
emoji/acento no nome — e isso **quebra no Windows** (o zip guarda UTF-8, o
Explorer decodifica na página legada e surgem arquivos duplicados
ilegíveis). Há um teste (`test_arquivos_do_projeto_tem_nome_ascii`) que falha
se alguém reintroduzir acento ou emoji em nome de arquivo. A pasta **não**
pode se chamar `pages/`, senão o Streamlit a descobre e duplica o menu.

## Onde vai doer se crescer (e o que fazer)

| Sintoma | Gatilho | Conserto |
|---|---|---|
| Erro de escrita concorrente | vários lançando ao mesmo tempo no SQLite | trocar `BOCHA_DB_URL` para o Neon |
| Primeiro acesso do dia demora | Neon hiberna | já tratado em `session.esperar_banco()` |
| Migração de schema | modelo ganhou coluna | `scripts/migrar.py` (ou Alembic, ver ADR 0001) |
