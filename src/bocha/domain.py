"""
Domínio puro — o coração das regras, sem tocar em banco, Streamlit ou I/O.

Aqui mora TODA a regra de pontuação da bocha. É Python puro de propósito:
pode ser testado num segundo, e trocar o banco ou a interface não encosta
nele. A UI e os serviços dependem daqui; daqui não se depende de ninguém.

O regulamento interno do clube não foi localizado. As regras abaixo foram
DERIVADAS das planilhas reais (a tabela de classificação e a de jogos):

    * Cada jogo tem 2 partidas ("2 PARTIDAS ATÉ 12 PONTOS"). Cada partida
      vai até 12 pontos; quem tem mais pontos vence a partida.
    * O RESULTADO de um jogo é contado em PARTIDAS ganhas: 2x0, 1x1 ou 0x2.
    * Pontos do campeonato (coluna PTS): vitória 2x0 = 2 pts, empate 1x1 =
      1 pt, derrota 0x2 = 0 pts. (Conferido linha a linha na planilha.)
    * SAL+ / SAL- = soma dos pontos pró / contra em TODAS as partidas.
    * TOTAL = SAL+ - SAL-  (o "saldo", usado como desempate).

Cada uma dessas afirmações está amarrada por um teste em tests/. Se o
regulamento aparecer e contrariar algo, muda-se AQUI e o teste acusa o
impacto — a regra não está espalhada pela tela.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# --- pesos da pontuação, em um só lugar -------------------------------------
# Deixados como constantes nomeadas (e não cravados no meio de um `if`) para
# que, no dia em que o clube publicar o regulamento e disser "empate vale 0",
# a mudança seja de uma linha e o teste correspondente aponte o que muda.
PONTOS_VITORIA = 2   # ganhou as 2 partidas (2x0)
PONTOS_EMPATE = 1    # cada lado ganhou 1 partida (1x1)
PONTOS_DERROTA = 0   # perdeu as 2 partidas (0x2)

# Pontos-alvo de uma partida ("até 12 pontos"). É um PADRÃO, não uma trava:
# fica guardado por jogo no banco para que um formato diferente (uma final
# até 15, por exemplo) não exija mexer no código.
PONTOS_PARA_VENCER_PARTIDA = 12


class Genero(str, Enum):
    """Naipe por sexo. O valor curto ('M'/'F') é o que vai para o banco."""

    MASCULINO = "M"
    FEMININO = "F"

    @property
    def extenso(self) -> str:
        return "Masculino" if self is Genero.MASCULINO else "Feminino"


class Modalidade(str, Enum):
    INDIVIDUAL = "individual"
    DUPLAS = "duplas"

    @property
    def extenso(self) -> str:
        return "Individual" if self is Modalidade.INDIVIDUAL else "Duplas"

    @property
    def qtd_atletas(self) -> int:
        """Quantos atletas formam uma equipe nesta modalidade."""
        return 1 if self is Modalidade.INDIVIDUAL else 2


class Naipe(str, Enum):
    """Divisão por nível técnico. A ordem aqui é do mais forte ao mais fraco."""

    OURO = "ouro"
    PRATA = "prata"
    BRONZE = "bronze"

    @property
    def extenso(self) -> str:
        return self.value.capitalize()


class StatusJogo(str, Enum):
    """
    Ciclo de vida de um jogo.

    O estado AGUARDANDO existe por causa da regra de negócio central: quando
    um ATLETA informa o placar (e não o funcionário), o resultado fica
    pendente até que o adversário ou o funcionário confirme. Isso é o que
    torna o auto-lançamento confiável sem depender da boa-fé de um só lado.
    """

    AGENDADO = "agendado"                    # marcado, sem placar
    AGUARDANDO = "aguardando_confirmacao"    # placar informado por um atleta
    CONFIRMADO = "confirmado"                # oficial (conta na classificação)


class Papel(str, Enum):
    """
    O que um usuário pode fazer.

    ATLETA: informa o placar dos PRÓPRIOS jogos (aqueles em que a sua equipe
            joga) e confirma placar lançado contra ele.
    ADMIN:  o funcionário do clube — informa qualquer placar e administra
            tudo (cria campeonatos, equipes, agenda, logins...).
    """

    ATLETA = "atleta"
    ADMIN = "admin"


# ---------------------------------------------------------------------------
# Objetos de cálculo — puros, sem banco. Recebem números, devolvem números.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PlacarPartida:
    """O placar de UMA partida (um dos dois games do jogo)."""

    pontos_casa: int
    pontos_visitante: int

    def vencedor_casa(self) -> bool | None:
        """True se a casa venceu, False se o visitante, None se empatou.

        Empate em uma partida não deveria acontecer (joga-se ATÉ alguém
        chegar a 12), mas se vier um dado assim do lançamento manual, o
        certo é não dar a partida a ninguém em vez de estourar — quem revisa
        vê o alerta e corrige.
        """
        if self.pontos_casa > self.pontos_visitante:
            return True
        if self.pontos_visitante > self.pontos_casa:
            return False
        return None


@dataclass(frozen=True)
class ResultadoJogo:
    """
    O resultado consolidado de um jogo, já reduzido a números.

    `partidas_casa`/`partidas_visitante` são os SETS (0, 1 ou 2). O resto
    são os totais de pontos, que alimentam SAL+ / SAL-.
    """

    partidas_casa: int
    partidas_visitante: int
    pontos_casa: int
    pontos_visitante: int

    @property
    def houve_empate(self) -> bool:
        return self.partidas_casa == self.partidas_visitante

    @property
    def casa_venceu(self) -> bool:
        return self.partidas_casa > self.partidas_visitante


def consolidar(partidas: list[PlacarPartida]) -> ResultadoJogo:
    """
    Transforma a lista de partidas de um jogo no resultado consolidado.

    É a única função que sabe converter "12-8, 10-12" em "1 set a 1, 22
    pontos pró e 20 contra". Todo o resto do sistema usa ISTO — não conta
    set na mão espalhado pelas telas.
    """
    sets_casa = sets_visitante = 0
    pts_casa = pts_visitante = 0
    for p in partidas:
        pts_casa += p.pontos_casa
        pts_visitante += p.pontos_visitante
        venc = p.vencedor_casa()
        if venc is True:
            sets_casa += 1
        elif venc is False:
            sets_visitante += 1
        # venc is None (empate na partida) não conta set para ninguém
    return ResultadoJogo(sets_casa, sets_visitante, pts_casa, pts_visitante)


@dataclass
class LinhaClassificacao:
    """
    Uma linha da tabela de classificação — espelha as colunas da planilha
    do clube: JOG, PTS, 2x0, 1x1, 0x2, SAL+, SAL-, TOTAL.

    É um acumulador: `adicionar_jogo` é chamado uma vez por jogo confirmado
    e vai somando. Fica no domínio (e não numa query SQL) porque é REGRA,
    não armazenamento — e regra testável vale mais que SQL esperto.
    """

    equipe_id: int
    jogos: int = 0
    pontos: int = 0          # PTS
    vitorias_2x0: int = 0    # coluna 2x0
    empates_1x1: int = 0     # coluna 1x1
    derrotas_0x2: int = 0    # coluna 0x2
    saldo_pro: int = 0       # SAL+
    saldo_contra: int = 0    # SAL-

    @property
    def total(self) -> int:
        """A coluna TOTAL da planilha: o saldo de pontos."""
        return self.saldo_pro - self.saldo_contra

    def adicionar_jogo(self, r: ResultadoJogo, *, sou_casa: bool) -> None:
        """
        Contabiliza UM jogo do ponto de vista desta equipe.

        `sou_casa` diz de que lado esta equipe estava, para saber se os
        pontos "pró" são os da casa ou os do visitante. Toda a assimetria
        casa/visitante fica presa aqui dentro.
        """
        self.jogos += 1
        meus_sets = r.partidas_casa if sou_casa else r.partidas_visitante
        sets_deles = r.partidas_visitante if sou_casa else r.partidas_casa
        self.saldo_pro += r.pontos_casa if sou_casa else r.pontos_visitante
        self.saldo_contra += r.pontos_visitante if sou_casa else r.pontos_casa

        if meus_sets > sets_deles:
            self.vitorias_2x0 += 1
            self.pontos += PONTOS_VITORIA
        elif meus_sets == sets_deles:
            self.empates_1x1 += 1
            self.pontos += PONTOS_EMPATE
        else:
            self.derrotas_0x2 += 1
            self.pontos += PONTOS_DERROTA


def ordenar_classificacao(linhas: list[LinhaClassificacao]) -> list[LinhaClassificacao]:
    """
    Ordena a tabela como o clube ordena.

    Critérios, na ordem (o primeiro que difere decide):
        1. PTS (mais pontos primeiro)
        2. TOTAL / saldo (SAL+ - SAL-)
        3. SAL+ (quem fez mais pontos)

    O critério 2 foi CONFIRMADO na planilha: no Grupo A, duas duplas
    empataram em 1 PTS e a de saldo -6 ficou acima da de saldo -26.

    O confronto direto (quem venceu quem no empate) é desempate comum em
    bocha, mas NÃO dá para inferir da planilha — não temos jogo a jogo lá.
    Fica registrado como possível critério futuro em docs/03-PONTUACAO.md;
    quando o regulamento aparecer, entra aqui como passo 2.5 e ganha teste.
    """
    return sorted(
        linhas,
        key=lambda l: (l.pontos, l.total, l.saldo_pro),
        reverse=True,
    )


def nome_campeonato(modalidade: Modalidade, genero: Genero, naipe: Naipe) -> str:
    """Nome de exibição padrão: 'Duplas Masculino Prata'."""
    return f"{modalidade.extenso} {genero.extenso} {naipe.extenso}"
