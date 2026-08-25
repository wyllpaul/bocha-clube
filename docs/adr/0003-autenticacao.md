# ADR 0003 — Autenticação: login por usuário e hash PBKDF2 do hashlib

- **Status:** aceito
- **Data:** 2026-08
- **Contexto:** o auto-lançamento (ADR 0002) exige saber *quem* é o atleta,
  então o login de senha única do projeto de corridas não serve. Cada pessoa
  precisa de login próprio, e isso obriga a guardar senhas com responsabilidade.

## Decisão

- **Login individual com papel** (`atleta`/`admin`), na tabela `usuario`,
  ligado opcionalmente a um `atleta`.
- **Senha nunca é guardada.** Guardamos `PBKDF2-HMAC-SHA256` com salt
  aleatório por usuário, usando **`hashlib` da biblioteca padrão**. O hash
  guarda as iterações usadas (`iteracoes$digest`), permitindo aumentar o
  custo no futuro sem invalidar senhas antigas. Comparação em tempo
  constante (`secrets.compare_digest`).
- **Primeiro admin** via `scripts/cli.py criar-admin` (idempotente), para
  resolver o ovo-e-galinha sem um cadastro aberto.

## Por quê PBKDF2 do hashlib (e não bcrypt/argon2)

- **Zero dependência nova.** É o valor que o projeto todo persegue — quanto
  menos coisa para instalar e manter, menos quebra no deploy do clube.
  bcrypt/argon2 são ótimos, mas trazem uma dependência (às vezes com binário
  compilado) para um ganho que, nesta escala, não muda o risco real.
- **PBKDF2 é padrão respeitado** (NIST) e, com iterações suficientes
  (240k por padrão), adequado ao modelo de ameaça de um clube: proteger as
  senhas **caso o banco vaze**.
- **Ajustável.** Subir `BOCHA_PBKDF2_ITERACOES` aumenta o custo; senhas
  antigas seguem validando porque o hash carrega o número que usou.

## O que isto não é (limites assumidos)

- Não substitui **HTTPS** (o Streamlit Cloud já serve em TLS).
- Não é **política de senha forte** — há só um mínimo contra senha vazia.
- Não há **rate-limiting** contra força bruta. Para uso interno, aceitável.

## Quando precisar de mais

Se um dia o painel ficar exposto na internet aberta e virar alvo:
1. subir `BOCHA_PBKDF2_ITERACOES`;
2. adicionar rate-limiting / bloqueio por tentativas;
3. só então avaliar argon2id — aí o custo da dependência se justifica.

Como o hash mora inteiro em `services/auth.py` e carrega suas próprias
iterações, essa evolução é local e não obriga resetar as senhas existentes.

## Alternativas consideradas

- **Senha única do clube (como corridas):** incompatível com “o atleta
  informa o próprio jogo” — não identifica a pessoa.
- **OAuth (Google/Streamlit):** bom, mas depende de todo atleta ter conta e
  adiciona configuração externa; excessivo para o clube agora.
- **bcrypt/argon2 já:** rejeitado pela dependência extra sem ganho relevante
  nesta escala — reavaliável (ver acima).
