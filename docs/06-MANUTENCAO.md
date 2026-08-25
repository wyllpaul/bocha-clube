# 06 — Manutenção

Guia de quem vai mexer no projeto depois. A regra de ouro é a de sempre:
**cálculo e regra ficam em `domain.py`/`services/`, nunca na tela.**

## Tarefas comuns

### Mudar a pontuação (quando o regulamento aparecer)
Tudo em `src/bocha/domain.py`:
- pesos de vitória/empate/derrota: `PONTOS_VITORIA`, `PONTOS_EMPATE`,
  `PONTOS_DERROTA`;
- alvo da partida: `PONTOS_PARA_VENCER_PARTIDA`;
- desempate: `ordenar_classificacao`.

Depois rode `python -m pytest`: os testes de `tests/test_domain.py` dizem na
hora se algo saiu do previsto. Atualize também `docs/03-PONTUACAO.md`.

### Adicionar confronto direto no desempate
Ver a nota em `docs/03-PONTUACAO.md`. O ponto de mudança é
`ordenar_classificacao`; como ela recebe só as linhas agregadas, você
precisará passar também os confrontos — faça isso em
`classificacao._linhas_do_grupo` e cubra com um teste.

### Ligar/desligar a confirmação pelo adversário
Variável `BOCHA_CONFIRMAR_PLACAR` (`1` liga, `0` desliga). Com `0`, o placar
do atleta já entra oficial. Não precisa mexer em código.

### Mudar o schema (coluna nova)
1. Edite `src/bocha/db/models.py`.
2. Em desenvolvimento (banco descartável), apague `data/*.db` e rode
   `python scripts/cli.py init`.
3. Em produção (Neon, com dados), adicione a coluna em `scripts/migrar.py`
   (dict `NOVAS`) e rode `python scripts/migrar.py` apontando para o Neon.
4. Se as mudanças ficarem frequentes, migre para **Alembic** (ver ADR 0001).

## Backup

- **SQLite (dev):** copiar o arquivo `data/bocha.db`. É o backup inteiro.
- **Neon (prod):** o Neon tem *point-in-time restore* no painel. Para um
  dump manual: `pg_dump "postgresql://...sslmode=require" > backup.sql`.

## Rotina saudável antes de um `git push`

```bash
python -m pytest -q          # 1) tudo verde?
python -m pyflakes src/ scripts/   # 2) import faltando / nome indefinido?
```

Os dois são rápidos e pegam a maioria dos deslizes. O teste
`test_arquivos_do_projeto_tem_nome_ascii` também roda aqui — ele impede
reintroduzir acento/emoji em nome de arquivo (que quebra no Windows).

## Diagnóstico rápido

| Sintoma | Onde olhar |
|---|---|
| Classificação "não conta" um jogo | o jogo está `confirmado`? é `fase='grupo'`? a equipe tem `grupo_id`? |
| Atleta não consegue lançar | o login tem `atleta_id`? o atleta está numa das equipes do jogo? |
| "Não consigo conectar no banco" | `docs/05-DEPLOY.md` → checklist |
| Erro de escrita concorrente (SQLite) | hora de migrar para o Neon |

## O que evitar

- **Colocar `if` de regra dentro de página Streamlit.** Se apareceu regra na
  tela, ela está no lugar errado — mova para `services/` e teste.
- **Renomear `paginas/` para `pages/`.** O Streamlit passaria a montar um
  segundo menu pelos nomes de arquivo (ver `docs/01-ARQUITETURA.md`).
- **Gravar a posição na tabela.** A colocação é sempre recalculada; não há
  campo para ela, de propósito.
