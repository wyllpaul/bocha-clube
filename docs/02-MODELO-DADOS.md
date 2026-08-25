# 02 — Modelo de dados

```
campeonato 1 ── N grupo
campeonato 1 ── N equipe            (a equipe pertence a UM campeonato)
grupo      1 ── N equipe            (equipe.grupo_id, pode ser NULL)
equipe     1 ── N equipe_atleta N ── 1 atleta   (1 p/ individual, 2 p/ duplas)
campeonato 1 ── N jogo              (casa e visitante são equipes)
jogo       1 ── N partida           (as partidas "até 12 pontos")
jogo       1 ── N evento_placar     (auditoria: quem informou/confirmou)
usuario    1 ── 0..1 atleta         (login do atleta; admin não precisa de atleta)
```

## As tabelas e o porquê de cada uma

### `atleta` — a pessoa
Existe independentemente de equipe ou login. Separar a pessoa da inscrição é
o que, no futuro, permite a ficha do atleta entre campeonatos. `sexo` mora
aqui porque define de quais naipes (M/F) o atleta pode participar.

### `usuario` — o login
Onde vive a regra central. `papel` ∈ {`atleta`, `admin`}. `atleta_id` liga o
login à pessoa (NULL para admin puro). **Não guardamos a senha** — só o hash
PBKDF2 e o salt (ver [adr/0003](adr/0003-autenticacao.md)). `atleta_id` é
único: um atleta tem no máximo um login. Ao apagar o atleta, o vínculo vira
NULL (`SET NULL`) em vez de destruir o histórico de login.

### `campeonato`
Único por (`ano`, `genero`, `modalidade`, `naipe`) — o banco impede
duplicata que criaria duas classificações. `pontos_por_partida` (padrão 12)
fica por campeonato para um torneio com formato diferente não exigir mexer
no código.

### `grupo`
A/B/C/D dentro de um campeonato. Único por (`campeonato_id`, `nome`).

### `equipe` + `equipe_atleta`
A inscrição no campeonato. `nome` é o rótulo de exibição
(`GILSON S. / POLEZA`) — guardado mesmo tendo os atletas, porque a planilha
do clube usa abreviações que nem sempre batem com o nome completo.
`equipe_atleta` liga 1 atleta (individual) ou 2 (duplas). `grupo_id` pode
ser NULL enquanto a equipe não foi sorteada.

### `jogo`
Confronto entre `equipe_casa_id` e `equipe_visitante_id`. Campos que fazem o
auto-lançamento funcionar:
- `status` ∈ {`agendado`, `aguardando_confirmacao`, `confirmado`} — **só
  `confirmado` conta na classificação**;
- `informado_por_id` / `informado_em` — quem lançou;
- `confirmado_por_id` / `confirmado_em` — quem referendou;
- `fase` (`grupo`/`final`/…) — só `grupo` entra na tabela do grupo.

### `partida`
Um game do jogo (`numero`, `pontos_casa`, `pontos_visitante`). Tabela filha,
e não 4 colunas no `jogo`, porque **o número de partidas é dado, não regra
de código**: o cálculo em `domain.consolidar()` recebe uma lista de qualquer
tamanho, então uma final "melhor de 3" não muda o schema.

### `evento_placar`
Trilha de auditoria. Uma linha por ação (`informou`/`confirmou`/`corrigiu`),
com o placar em texto legível. **Nunca é apagada.** Com resultado
auto-lançado, é o que resolve disputa sem depender da memória de ninguém.

## Decisões que valem registro

- **`UniqueConstraint` em toda chave natural** (campeonato, grupo, partida,
  equipe_atleta): o banco impede fisicamente o dado impossível, antes de a
  regra em Python ter chance de falhar.
- **Cascade pensado, não automático.** Apagar campeonato leva grupos,
  equipes e jogos (é a raiz). Mas apagar atleta faz `SET NULL` no login e no
  vínculo do rosto — apagar a pessoa não pode destruir histórico em silêncio.
- **Colocação NÃO é gravada.** Diferente das colocações de corrida, a
  posição na tabela de bocha é sempre recalculada de PTS/saldo na hora: é
  barato (poucas equipes por grupo) e evita valor gravado que desatualiza.
