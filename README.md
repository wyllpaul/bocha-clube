# 🎯 Painel de Bocha do Clube

Controle dos campeonatos internos de bocha: cada **atleta informa o placar
dos próprios jogos** pelo seu login, e a **classificação é calculada
sozinha**. O funcionário do clube deixa de ser o gargalo que digita tudo.

Feito em **Python 3.12 + Streamlit + SQLAlchemy**, com **SQLite** no
desenvolvimento e **Postgres (Neon)** em produção. Mesma arquitetura do
projeto de corridas do clube, para no futuro caber num portal único.

---

## Começar em 3 minutos (local)

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/cli.py init                                   # cria o banco (SQLite)
python scripts/cli.py criar-admin --login admin --senha admin123
streamlit run src/bocha/ui/app.py                           # abre em http://localhost:8501
```

Quer ver com dados de exemplo? `python scripts/cli.py seed-exemplo`
(cria admin `admin/admin123` e o atleta `gilson/bocha123`).

## Como funciona, em uma imagem

```
Atleta loga → informa placar do seu jogo  →  fica "aguardando"
Adversário loga → confirma                →  vira "confirmado"
                                              → entra na classificação
Funcionário → faz tudo isso p/ qualquer jogo (e já confirmado) + administra
```

A classificação usa as mesmas colunas da planilha do clube: **JOG, PTS, 2x0,
1x1, 0x2, SAL+, SAL-, TOTAL**. Regra: 2 pts por vitória (2x0), 1 pt por
empate (1x1); desempate por saldo (TOTAL).

## O que está pronto

- Login individual por atleta + papel de funcionário (admin).
- Auto-lançamento de placar com confirmação do adversário (ligável/desligável).
- Classificação automática por grupo, só com jogos confirmados.
- Telas públicas (classificação e calendário) e área de administração completa.
- Trilha de auditoria de placar (quem informou/confirmou; nada é apagado).
- 17 testes automatizados (regras, serviços, seed) — todos passando.

## Documentação

Leia antes de mexer — cada decisão explica **o porquê**, no padrão do projeto
de corridas.

| Doc | Assunto |
|---|---|
| [docs/00-VISAO-GERAL](docs/00-VISAO-GERAL.md) | problema, regras de negócio, glossário |
| [docs/01-ARQUITETURA](docs/01-ARQUITETURA.md) | as 4 camadas e o fluxo do placar |
| [docs/02-MODELO-DADOS](docs/02-MODELO-DADOS.md) | tabelas e relações |
| [docs/03-PONTUACAO](docs/03-PONTUACAO.md) | **como as regras foram lidas das planilhas** |
| [docs/04-AUTENTICACAO](docs/04-AUTENTICACAO.md) | login, papéis, hash de senha |
| [docs/05-DEPLOY](docs/05-DEPLOY.md) | Neon + Streamlit Cloud, passo a passo |
| [docs/06-MANUTENCAO](docs/06-MANUTENCAO.md) | como dar manutenção sem quebrar |
| [docs/09-COMANDOS](docs/09-COMANDOS.md) | referência de comandos |
| [docs/adr/](docs/adr/) | decisões de arquitetura (stack, auto-lançamento, auth) |

## ⚠️ Sobre o regulamento

O regulamento interno **não foi localizado**; as regras de pontuação foram
**derivadas das duas planilhas reais** e estão amarradas por testes. Quando o
regulamento oficial aparecer, confira contra [docs/03-PONTUACAO](docs/03-PONTUACAO.md)
e ajuste `src/bocha/domain.py` (a regra está num arquivo só). Ver também a
nota sobre **confronto direto** no mesmo doc.

## Rodar os testes

```bash
python -m pytest -q
```
