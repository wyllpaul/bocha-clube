# 00 — Visão geral

## O problema

O clube realiza campeonatos internos de bocha. Hoje o controle é uma
planilha: o funcionário monta a tabela de jogos, recebe os resultados e
atualiza a classificação na mão. Duas dores:

1. **Todo resultado passa pelo funcionário.** Ele vira gargalo — nada é
   lançado sem ele, e erro de digitação é dele.
2. **A classificação é recalculada à mão.** Pontos, saldo e desempate saem
   de conta feita a cada rodada, e a foto da planilha é a única fonte.

Este sistema resolve as duas: **cada atleta informa o placar dos próprios
jogos** pelo seu login, e a **classificação é calculada sozinha** a partir
dos jogos confirmados.

## O regulamento (derivado, não oficial)

O regulamento interno não foi localizado. As regras de pontuação foram
**derivadas das duas planilhas reais** (a tabela de classificação e a de
jogos). O que foi lido está em [docs/03-PONTUACAO.md](03-PONTUACAO.md) e
amarrado por testes. **Quando o regulamento aparecer**, o lugar de ajustar é
`src/bocha/domain.py` — a regra está num arquivo só, não espalhada pela tela.

## As regras de negócio que mandam no sistema

1. **Um atleta é uma pessoa; uma equipe é uma inscrição.** A pessoa
   (`atleta`) existe independentemente da dupla. É isso que permite, no
   futuro, ver a história de alguém entre naipes e anos — o que a planilha
   não faz.

2. **Um campeonato é Gênero × Modalidade × Naipe, num ano.** Ex.: *Duplas
   Masculino Prata 2026*. Não se cria dois iguais no mesmo ano (o banco
   impede) — seriam duas classificações concorrentes.

3. **Só o funcionário lança resultado oficial direto. O atleta lança, o
   adversário confirma.** Quando um atleta informa o placar, ele fica
   *aguardando confirmação*; vira oficial quando o adversário (ou o
   funcionário) confirma. É a trava que torna o auto-lançamento confiável
   sem depender da boa-fé de um só lado. Detalhes e alternativas em
   [docs/adr/0002](adr/0002-auto-lancamento-placar.md).

4. **A classificação lê SÓ o que está confirmado.** Placar pendente não
   move a tabela. Assim ninguém sobe de posição por conta própria.

5. **Nada de placar é apagado — é substituído com registro.** Corrigir um
   placar gera um evento novo (`evento_placar`), não a troca silenciosa do
   anterior. Com auto-lançamento, saber *quem* digitou e *quem* confirmou
   cada jogo é o que resolve disputa.

6. **O cálculo é do domínio, não da tela nem do SQL.** PTS, 2x0/1x1/0x2,
   SAL+/SAL- e desempate vivem em Python puro e testável
   (`domain.LinhaClassificacao`). A UI só desenha o resultado.

## Papéis

| Papel | Pode |
|---|---|
| **Atleta** | Ver tudo que é público; informar/corrigir o placar dos **próprios** jogos; confirmar placar lançado pelo adversário; trocar a própria senha. |
| **Funcionário (admin)** | Tudo do atleta, para **qualquer** jogo (e já confirmado); criar campeonatos, grupos, atletas, equipes; agendar jogos; criar logins. |

## Glossário

| Termo | Significado |
|---|---|
| **Campeonato** | Gênero × Modalidade × Naipe, num ano. Ex.: *Duplas Masculino Prata 2026*. |
| **Naipe** | Divisão por nível: Ouro, Prata, Bronze. |
| **Modalidade** | Individual (1 atleta) ou Duplas (2 atletas). |
| **Grupo** | Chave da fase de grupos (A, B, C, D). |
| **Equipe** | Uma inscrição no campeonato: uma dupla, ou um atleta no individual. |
| **Jogo** | Confronto entre duas equipes. Tem 1..N partidas. |
| **Partida** | Um "game" do jogo, jogado até 12 pontos. |
| **Resultado (do jogo)** | Sets ganhos: 2x0, 1x1 ou 0x2. |
| **PTS** | Pontos do campeonato: 2 por vitória (2x0), 1 por empate (1x1). |
| **SAL+ / SAL-** | Soma dos pontos das partidas, pró e contra. |
| **TOTAL** | Saldo = SAL+ − SAL−. Primeiro critério de desempate. |
| **Confirmado** | Jogo cujo placar é oficial e conta na classificação. |
