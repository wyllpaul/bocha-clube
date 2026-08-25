# 09 — Comandos

Referência rápida. Em todos, rode a partir da raiz do projeto e com a venv
ativada.

## Preparar o ambiente (uma vez)

```bash
python -m venv .venv
# Linux/Mac:
source .venv/bin/activate
# Windows (PowerShell):
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

## Rodar o app localmente

```bash
python scripts/cli.py init                                  # cria o schema (SQLite em data/)
python scripts/cli.py criar-admin --login admin --senha admin123
streamlit run src/bocha/ui/app.py
```

Abre em <http://localhost:8501>. Sem `BOCHA_DB_URL`, usa SQLite local em
`data/bocha.db`.

## Dados de exemplo (demonstração)

```bash
python scripts/cli.py seed-exemplo
```
Cria o campeonato *Duplas Masculino Prata 2026* com o Grupo A completo, o
admin `admin/admin123` e o atleta `gilson/bocha123`.

## Testes e verificação

```bash
python -m pytest -q                 # suíte completa (rápida)
python -m pytest tests/test_domain.py -v   # só as regras de pontuação
python -m pyflakes src/ scripts/    # import faltando / nome indefinido
```

> Use sempre `python -m pytest` (e não `pytest` puro): garante a venv certa.

## Relatórios pela linha de comando

```bash
python scripts/cli.py campeonatos   # lista campeonatos e grupos
python scripts/cli.py atletas       # lista atletas
```

## Apontar para o Postgres (Neon)

```bash
# Linux/Mac
export BOCHA_DB_URL="postgresql+psycopg://usuario:senha@ep-xxxx.neon.tech/neondb?sslmode=require"
# Windows (PowerShell)
$env:BOCHA_DB_URL="postgresql+psycopg://usuario:senha@ep-xxxx.neon.tech/neondb?sslmode=require"

python scripts/cli.py init          # cria o schema no Neon
```

## Migrar schema (banco com dados)

```bash
python scripts/migrar.py            # aplica colunas novas de forma idempotente
```

## Docker (opcional)

```bash
docker build -t bocha-clube .
docker run -p 8501:8501 -e BOCHA_DB_URL="postgresql+psycopg://...sslmode=require" bocha-clube
```

## Variáveis de ambiente

| Variável | Padrão | Para quê |
|---|---|---|
| `BOCHA_DB_URL` | SQLite em `data/bocha.db` | conexão do banco |
| `BOCHA_LOGIN_ADMIN` | `admin` | login do 1º admin (`criar-admin`) |
| `BOCHA_SENHA_ADMIN` | — | senha do 1º admin (`criar-admin`) |
| `BOCHA_CONFIRMAR_PLACAR` | `1` | `1` exige confirmação do adversário; `0` não |
| `BOCHA_PBKDF2_ITERACOES` | `240000` | custo do hash de senha |
