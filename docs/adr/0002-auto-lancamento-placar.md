# ADR 0002 — Auto-lançamento de placar com confirmação do adversário

- **Status:** aceito
- **Data:** 2026-08
- **Contexto do pedido:** a motivação central do projeto é **livrar o
  funcionário de subir todos os resultados**. Cada atleta deve ter um login
  que permita informar o placar dos próprios jogos; o funcionário também
  informa e, além disso, administra o resto.

## Decisão

Todo jogo tem um `status`:

```
agendado → aguardando_confirmacao → confirmado
```

- **Atleta** informa o placar de um jogo em que joga → entra como
  `aguardando_confirmacao`.
- **Adversário** (um atleta da OUTRA equipe) OU o **funcionário** confirma →
  `confirmado`.
- **Funcionário** que informa o placar → entra `confirmado` direto (ele é a
  autoridade).
- Quem informou **não** pode confirmar o próprio lançamento.
- A **classificação lê só `confirmado`.**
- Um interruptor (`BOCHA_CONFIRMAR_PLACAR`) permite desligar a confirmação:
  aí o placar do atleta já entra oficial.

Cada ação grava um `evento_placar` (quem/quando/o quê), que nunca é apagado.

## Por quê

- **Confiança sem gargalo.** Deixar cada atleta lançar resolve o gargalo,
  mas quem lança é parte interessada. Exigir que o **outro lado** confirme dá
  a mesma confiança que o funcionário dava, sem que ele precise digitar tudo.
- **O funcionário continua podendo tudo.** Ele lança e confirma qualquer
  jogo — o auto-lançamento é um alívio, não uma amarra.
- **Auditoria em vez de confiança cega.** Com resultado descentralizado, a
  trilha `evento_placar` é o que resolve “mas eu pus outro placar”. Corrigir
  é um evento novo, não uma troca silenciosa.
- **Ajustável ao clube.** Onde disputa de placar não é problema, o
  interruptor evita a etapa extra.

## Alternativas consideradas

- **Confiar no lançamento unilateral do atleta.** Simples, mas abre porta a
  erro e a placar interesseiro sem contraparte. Vira o padrão só quando o
  clube liga `BOCHA_CONFIRMAR_PLACAR=0`, ciente do trade-off.
- **Só o funcionário lança (como hoje).** É exatamente o problema que o
  projeto veio resolver.
- **Aprovação sempre pelo funcionário.** Reintroduz o gargalo; o funcionário
  fica como caminho alternativo, não obrigatório.

## Consequências

- Um jogo pode ficar “pendente” se o adversário não confirmar. Mitigação: o
  funcionário confirma pela aba **Placar**, que destaca os pendentes.
- A regra de “quem pode confirmar” exige saber a equipe de quem informou —
  implementado e testado em `services/jogos.py`
  (`test_atleta_lanca_fica_aguardando_e_adversario_confirma`).
