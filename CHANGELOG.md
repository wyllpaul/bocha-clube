# Changelog

Registro do que foi feito e **por quê** — no padrão pedido para o projeto.
Segue o espírito de *Keep a Changelog*.

## [0.1.0] — 2026-08

Primeira versão do painel de bocha. Construído do zero, imitando a
arquitetura e o padrão de documentação do projeto de corridas do clube.

### Ponto de partida
- Não havia regulamento interno disponível. As regras foram **derivadas de
  duas planilhas reais** (classificação e tabela de jogos) e amarradas por
  testes. Ver `docs/03-PONTUACAO.md`. *Por quê:* sem o documento oficial, a
  planilha é a fonte de verdade mais confiável — e deixar a derivação
  explícita e testável permite corrigir com segurança quando o regulamento
  aparecer.

### Adicionado — domínio (regras puras)
- `domain.py` com enums (Gênero, Modalidade, Naipe, StatusJogo, Papel),
  `PlacarPartida`, `ResultadoJogo`, `LinhaClassificacao` e `consolidar` /
  `ordenar_classificacao`. *Por quê:* concentrar a regra de pontuação em
  Python puro, testável e independente de banco ou tela — é o coração que
  não pode quebrar.
- Pontuação: 2 pts por vitória (2x0), 1 por empate (1x1), 0 por derrota;
  SAL+/SAL-/TOTAL; desempate PTS → TOTAL → SAL+. *Por quê:* foi o que a
  planilha mostrou, conferido linha a linha (documentado no doc 03).

### Adicionado — dados
- Modelo com `atleta`, `usuario`, `campeonato`, `grupo`, `equipe`,
  `equipe_atleta`, `jogo`, `partida`, `evento_placar`. *Por quê de escolhas
  específicas:*
  - **atleta separado de equipe** — a pessoa existe além da dupla, para
    histórico futuro entre naipes/anos;
  - **partida em tabela filha** — o número de partidas é dado, não código;
  - **evento_placar imutável** — com placar descentralizado, auditoria
    resolve disputa;
  - **unicidade em chaves naturais** — o banco impede o dado impossível
    antes da regra em Python.

### Adicionado — serviços
- `auth.py`: login por usuário com papel; hash **PBKDF2 do hashlib** (sem
  dependência nova); primeiro admin idempotente. *Por quê:* o auto-lançamento
  exige identificar o atleta; PBKDF2 padrão basta para a escala do clube
  (ADR 0003).
- `campeonatos.py`: CRUD de campeonato/grupo/atleta/equipe, com validação de
  quantidade de atletas e de sexo × gênero. *Por quê:* barrar cedo o cadastro
  que corromperia a classificação depois.
- `jogos.py`: agendar, **informar placar**, **confirmar placar**. Atleta
  lança → aguardando; adversário/admin confirma → confirmado; admin já
  confirma. *Por quê:* é a regra que motivou o projeto (ADR 0002).
- `classificacao.py`: monta a tabela por grupo lendo **só jogos
  confirmados**. *Por quê:* impedir que placar não referendado mova a tabela.

### Adicionado — interface (Streamlit)
- Navegação por `st.navigation` que **muda conforme o papel** (público /
  atleta / funcionário); páginas em `paginas/` com **nomes ASCII**. *Por
  quê:* nome de arquivo com acento/emoji quebra ao descompactar no Windows
  (herdado do aprendizado do projeto de corridas).
- Páginas: Classificação (home), Jogos (calendário), Meus Jogos (atleta
  lança/confirma), Entrar/Minha conta, Administração (campeonatos, atletas,
  equipes, agenda, placar, logins).

### Adicionado — scripts, testes, deploy
- `scripts/cli.py` (init, criar-admin, seed-exemplo, relatórios),
  `scripts/seed_exemplo.py` (dados consistentes e conferidos por teste),
  `scripts/migrar.py` (migração leve idempotente).
- 17 testes (domínio, serviços, seed) — todos passando. *Por quê:* a regra e
  o fluxo de confirmação são o que não pode regredir.
- `Dockerfile`, `.streamlit/config.toml` (tema fixo), `.env.example`,
  `secrets.toml.example`, `.gitignore`/`.gitattributes` pensados para não
  vazar segredo nem dado pessoal.

### Correções pós-primeiro-deploy
- **Admin não era criado em produção.** O app não lia `BOCHA_SENHA_ADMIN` no
  startup — só o `cli.py` lia —, então em produção o login recusava porque
  não havia admin no banco. Agora `ui/_comum._semear_admin_inicial` cria o
  primeiro admin a partir do Secret (idempotente), sem exigir conexão direta
  ao Postgres a partir da máquina do clube (a porta 5432 costuma estar
  bloqueada em redes locais).
- **Corrida na criação do schema no Neon.** No primeiro deploy, o app
  conectava mas estourava `UniqueViolation` em `pg_class_relname_nsp_index`.
  *Causa:* `create_all` faz "checa-se-existe → cria", que não é atômico; com
  o Streamlit reexecutando o script e o Neon atrás de um pooler, dois
  processos criaram a mesma tabela ao mesmo tempo. *Correção:* `criar_schema`
  agora serializa a criação com um advisory lock do Postgres
  (`pg_advisory_xact_lock`), roda uma vez por processo e trata "já existe"
  como sucesso. A tela de erro passou a separar "não conectou" (URL/senha) de
  "conectou mas falhou no schema", para não apontar culpa errada.

### Correções durante o desenvolvimento
- Placar não aparecia na classificação após ser informado. *Causa:* as
  partidas estavam sendo inseridas por `jogo_id` solto, deixando a coleção
  `jogo.partidas` desatualizada na mesma sessão. *Correção:* gravar pela
  relação (`jogo.partidas = [...]`) com cascade delete-orphan. Coberto pelo
  smoke test do round-robin e pelo `test_seed`.
- Substituído `use_container_width` (obsoleto após 2025-12-31) por
  `width="stretch"` em toda a UI.
- Removidos imports não usados (pyflakes limpo).

### Pendências conhecidas (próximas versões)
- **Confronto direto** no desempate: não é inferível das planilhas; ponto de
  mudança já isolado em `ordenar_classificacao` (ver doc 03).
- **Fase final / mata-mata:** o campo `fase` já existe; falta a tela.
- **Alembic:** enquanto o schema muda pouco, `scripts/migrar.py` basta
  (ADR 0001).
