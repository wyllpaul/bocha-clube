# 04 — Autenticação e papéis

## O que muda em relação ao projeto de corridas

No painel de corridas, o login era **uma senha só do clube** — bastava
provar que "era do clube". Aqui não serve: a regra central é o **atleta
lançar o próprio placar**, e para isso o sistema precisa saber *quem* é o
atleta. Logo, cada pessoa tem um login individual, com papel.

## Papéis

| Papel | Coluna `usuario.papel` | Para quem |
|---|---|---|
| Atleta | `atleta` | cada jogador; ligado a um `atleta` por `atleta_id` |
| Admin | `admin` | o funcionário do clube; pode não ter `atleta` |

O que cada um pode está em [00-VISAO-GERAL](00-VISAO-GERAL.md#papéis) e é
imposto no código por `services/jogos.usuario_pode_informar` e pelos
guardas `exigir_login` / `exigir_admin` em `ui/_comum.py`.

## Como a senha é guardada

Nunca guardamos a senha. Guardamos, em `usuario`:
- `senha_salt`: 16 bytes aleatórios por usuário (hex);
- `senha_hash`: no formato `iteracoes$hexdigest`, onde o digest é
  `PBKDF2-HMAC-SHA256(senha, salt, iteracoes)`.

Guardar as **iterações dentro do hash** permite aumentar o custo no futuro
(subir `BOCHA_PBKDF2_ITERACOES`) sem invalidar as senhas já cadastradas: a
verificação relê o número que foi usado quando aquela senha foi gravada. A
comparação usa `secrets.compare_digest` (tempo constante).

O porquê de PBKDF2 (e não bcrypt/argon2) está no
[ADR 0003](adr/0003-autenticacao.md): resumidamente, é da biblioteca padrão,
não adiciona dependência, e é adequado à escala de um clube.

## O primeiro admin (problema do ovo e da galinha)

Sem admin, ninguém cria logins pela tela. Há **dois caminhos**, e o certo
depende de onde você está:

**Em produção (Streamlit Cloud + Neon): pelos Secrets.** Defina nos Secrets
do app:

```toml
BOCHA_LOGIN_ADMIN = "admin"
BOCHA_SENHA_ADMIN = "uma-senha-forte"
```

No próximo carregamento, o app cria esse admin sozinho (função
`_semear_admin_inicial` em `ui/_comum.py`, que chama
`auth.garantir_admin_inicial`). É **idempotente**: só cria se ainda não
houver admin. *Por que pelo app e não pelo `cli.py`:* muitas redes bloqueiam
a saída na porta 5432, então a máquina do clube pode não conseguir conectar
direto no Postgres do Neon para rodar o `criar-admin`. Deixar o app semear a
partir do Secret resolve sem depender dessa conexão.

> ⚠️ O Secret é só a **semente do primeiro acesso**. Depois de o admin
> existir, mudar `BOCHA_SENHA_ADMIN` **não** troca a senha dele — a troca é
> feita em **Minha conta**. Isso é proposital: a senha real vive (em hash) no
> banco, não no Secret.

**Em desenvolvimento (SQLite local): pelo CLI.**

    python scripts/cli.py criar-admin --login admin --senha SUA_SENHA

Também idempotente. Depois disso, todo o resto (logins de atleta, um segundo
admin) sai pela aba **Logins** da Administração.

## Sessão e alcance (o que isto NÃO é)

O "logado" fica na sessão do navegador do Streamlit. Guardamos só o
`usuario_id` e recarregamos o usuário a cada rerun — assim papel e status
"ativo" estão sempre atuais, e não há objeto SQLAlchemy destacado de sessão.

Este mecanismo protege **o banco** (se vazar, ninguém lê as senhas) e separa
**quem faz o quê**. Ele **não** substitui:
- **HTTPS** — use sempre a URL `https://` do Streamlit Cloud;
- **política de senha forte** — há só um mínimo de 4 caracteres, contra
  senha vazia por engano;
- **proteção contra força bruta** — para uso interno de clube é aceitável;
  se um dia expuser à internet aberta, veja "quando precisar de mais" no
  ADR 0003.

## Redefinir senha

- O próprio usuário troca na página **Minha conta**.
- O funcionário pode recriar o acesso pela aba **Logins** (útil quando o
  atleta esquece a senha).
