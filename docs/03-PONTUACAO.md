# 03 — Pontuação (derivada das planilhas)

> ⚠️ O regulamento interno não foi localizado. **Tudo aqui foi lido das duas
> planilhas reais** (a foto da classificação e a da tabela de jogos). Cada
> afirmação tem um teste em `tests/test_domain.py`. Se o regulamento
> aparecer e divergir, ajuste `src/bocha/domain.py` — está tudo num lugar só.

## O formato de um jogo

Cabeçalho da planilha de jogos: **"2 PARTIDAS ATÉ 12 PONTOS"**.

- Um jogo tem **2 partidas** (games). Cada partida vai **até 12 pontos**.
- O **RESULTADO** do jogo é contado em **partidas ganhas**: `2x0`, `1x1`,
  `0x2`. (Ex. lido: `SALÁRIO/JADER 8, 2` × `ICANOR/NAS 12, 12` →
  resultado `0 x 2`.)

O "até 12" é um **padrão**, não uma trava rígida: o código aceita placar de
partida com qualquer número (uma partida pode terminar por tempo), e guarda
o alvo por campeonato (`campeonato.pontos_por_partida`). O que o código
recusa é partida **empatada** (não define vencedor) e ponto **negativo**.

## As colunas da classificação

Lidas da foto da tabela (BOCHA 2026 — MASCULINO — DUPLAS PRATA):

| Coluna | O que é | Como o código calcula |
|---|---|---|
| **JOG** | jogos disputados | conta os jogos confirmados da equipe |
| **PTS** | pontos do campeonato | **2** por vitória (2x0), **1** por empate (1x1), **0** por derrota (0x2) |
| **2x0** | vitórias por 2 sets | conta jogos ganhos 2 a 0 |
| **1x1** | empates | conta jogos 1 a 1 |
| **0x2** | derrotas | conta jogos perdidos 0 a 2 |
| **SAL+** | pontos pró | soma dos pontos da equipe em todas as partidas |
| **SAL-** | pontos contra | soma dos pontos do adversário |
| **TOTAL** | saldo | SAL+ − SAL− |

### Como a regra de PTS foi confirmada
Batendo linha a linha na foto:
- `GILSON/POLEZA`: 2×(2x0) → PTS 4. ✔ (2 pts por vitória)
- `JOEL/LUIZ MARQUES`: 1×(2x0) + 1×(0x2) → PTS 2. ✔
- `BRUNNO/ROGÉRIO`: 1×(1x1) + 1×(0x2) → PTS 1. ✔ (1 pt por empate)
- `FERNANDO/XIRU` (Grupo C, 3 jogos): 2×(2x0) + 1×(1x1) → PTS 5. ✔

### Como o TOTAL foi confirmado
`SAL+ − SAL−` bate em todas as linhas: 48−15=33, 34−35=−1, 62−40=22,
72−33=39, 49−92=−43…

## Desempate

Observado na foto: no Grupo A, `BRUNNO` (saldo −6) ficou **acima** de
`FLÁVIO` (saldo −26) com os mesmos 1 PTS. Logo o primeiro desempate é o
**TOTAL (saldo)**.

Ordem implementada em `domain.ordenar_classificacao`:

1. **PTS** (mais pontos)
2. **TOTAL** (maior saldo) — confirmado na planilha
3. **SAL+** (mais pontos pró) — critério de reserva razoável

> **Confronto direto** (quem venceu quem, em caso de empate) é desempate
> comum em bocha, mas **não dá para inferir da planilha** (ela só traz
> agregados). Quando o regulamento aparecer, se for esse o critério, ele
> entra como passo **2.5** em `ordenar_classificacao` e ganha um teste. O
> ponto de mudança já está isolado ali.

## Onde mexer se o regulamento mudar

Tudo em `src/bocha/domain.py`:
- pesos: `PONTOS_VITORIA`, `PONTOS_EMPATE`, `PONTOS_DERROTA`;
- alvo da partida: `PONTOS_PARA_VENCER_PARTIDA` (e `campeonato.pontos_por_partida`);
- desempate: `ordenar_classificacao`.

Cada um tem teste correspondente em `tests/test_domain.py`.
