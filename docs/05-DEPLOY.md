# 05 — Deploy (Neon + Streamlit Community Cloud)

Roteiro para colocar no ar de graça: banco no **Neon** (Postgres gerenciado)
e app no **Streamlit Community Cloud**. Tempo: ~20 minutos.

## Passo 1 — Banco no Neon

1. Crie conta em <https://neon.tech> e um projeto (região mais perto de
   você, ex.: `AWS us-east-2`).
2. Em **Dashboard → Connection string**, copie a string. Ela vem assim:
   ```
   postgresql://usuario:senha@ep-xxxx.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```
3. **Adapte para o formato que o projeto usa** (driver `psycopg`):
   ```
   postgresql+psycopg://usuario:senha@ep-xxxx.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```
   - troque `postgresql://` por `postgresql+psycopg://`;
   - **mantenha** o `?sslmode=require` no fim (o Neon exige TLS);
   - se a senha tiver `@ / # % :`, gere outra só com letras e números — esses
     caracteres quebram a URL.

> **Hibernação.** No plano free o Neon dorme após alguns minutos sem uso; o
> primeiro acesso do dia demora alguns segundos. O app já trata isso
> (`session.esperar_banco()` com spinner). É esperado, não é erro.

## Passo 2 — Código no GitHub

```bash
git init
git add .
git commit -m "Projeto inicial do painel de bocha"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/bocha-clube.git
git push -u origin main
```

O `.gitignore` já barra `data/`, `.env` e `secrets.toml` — **confira** que
nenhum segredo foi para o commit antes do push.

## Passo 3 — App no Streamlit Community Cloud

1. Entre em <https://share.streamlit.io> com o GitHub.
2. **New app** → escolha o repositório, branch `main`.
3. **Main file path:** `src/bocha/ui/app.py`.
4. **Advanced settings → Secrets:** cole (com sua string do Passo 1):
   ```toml
   BOCHA_DB_URL = "postgresql+psycopg://usuario:senha@ep-xxxx.aws.neon.tech/neondb?sslmode=require"
   BOCHA_LOGIN_ADMIN = "admin"
   BOCHA_SENHA_ADMIN = "uma-senha-forte"
   BOCHA_CONFIRMAR_PLACAR = "1"
   ```
5. **Deploy**. O schema é criado sozinho no primeiro acesso.

## Passo 4 — Criar o primeiro admin

O `criar-admin` precisa rodar uma vez contra o banco de produção. Duas
formas:

**A) Da sua máquina** (mais simples), apontando para o Neon:
```bash
# Linux/Mac
export BOCHA_DB_URL="postgresql+psycopg://...sslmode=require"
python scripts/cli.py criar-admin --login admin --senha SUA_SENHA
```
```powershell
# Windows (PowerShell)
$env:BOCHA_DB_URL="postgresql+psycopg://...sslmode=require"
python scripts/cli.py criar-admin --login admin --senha SUA_SENHA
```

**B) Pelo próprio app:** deixe `BOCHA_SENHA_ADMIN` nos Secrets e, no primeiro
deploy, use a aba Logins depois de entrar — mas para isso o admin já precisa
existir, então na prática a forma (A) é a que resolve o ovo-e-galinha.

Depois disso, entre no app com `admin` / sua senha e cadastre campeonatos,
atletas, equipes e logins pela tela.

## Atualizar depois

`git push` na branch `main` → o Streamlit Cloud redeploya sozinho. O banco
(Neon) não é afetado pelo redeploy: os dados ficam.

## Checklist de "não subiu"

| Sintoma | Causa provável |
|---|---|
| Tela "Não consegui conectar" | senha errada na URL, faltou `sslmode=require`, ou caractere especial na senha |
| Erro de driver `psycopg` | esqueceu de trocar `postgresql://` por `postgresql+psycopg://` |
| App não acha `app.py` | Main file path errado — é `src/bocha/ui/app.py` |
| Primeiro acesso do dia lento | Neon acordando; normal |
