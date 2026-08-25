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

Sem admin, ninguém cria logins pela tela. A saída é
`auth.garantir_admin_inicial`, chamada por:

    python scripts/cli.py criar-admin --login admin --senha SUA_SENHA

É **idempotente**: se já existe qualquer admin, não faz nada. Depois disso,
todo o resto (logins de atleta, um segundo admin) sai pela aba **Logins** da
Administração.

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
