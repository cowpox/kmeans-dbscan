"""Bloco KO: recapitulação do k-means original (uma thread), passo a passo.

Cada cena mostra um único passo e começa no quadro em que a anterior parou, para a
troca de slide não saltar. Na tela ficam só o plano, a faixa de índices, o número da
etapa e balões com setas; a explicação de cada passo é falada na apresentação.
"""
import math
import random

from manim import (
    Circle, Create, DashedVMobject, FadeIn, FadeOut, GrowFromCenter, LaggedStart,
    UpdateFromAlphaFunc, UpdateFromFunc, VGroup, linear,
)

import componentes as comp
import dataset
import sim_kmeans
import tema
from componentes import (
    CenaBase, Faixa, Plano, centro, escrever, etapa, ligar, linha, seta_com_texto, valor_pilula,
)
from tema import px

PONTOS, PARAMETROS = dataset.carregar()
EXECUCAO = sim_kmeans.executar(PONTOS, PARAMETROS["k"], PARAMETROS["seed"])
ITS = EXECUCAO.iteracoes
K = PARAMETROS["k"]
N = len(PONTOS)
PASSOS = ["Centros iniciais", "Atribuição", "Atualização", "Repetir até convergir"]
SEMENTES = [PONTOS[i] for i in EXECUCAO.sementes]
UM_A_UM = 5  # índices 0..4 são mostrados ponto a ponto
MUDARAM = [i for i in range(N) if ITS[1].rotulos[i] != ITS[0].rotulos[i]]


def num(valor, casas=1):
    """Número no formato brasileiro (1.234,5)."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def centros_apos(t):
    """Centros (coordenadas do dataset) depois de ``t`` iterações completas."""
    return SEMENTES if t == 0 else ITS[t - 1].centros


def historico(t):
    return [[SEMENTES[c]] + [ITS[i].centros[c] for i in range(t)] for c in range(K)]


def parcial(iteracao, ate):
    """Rótulos da iteração (1, 2, ...) só até o índice ``ate`` (exclusive)."""
    rotulos = ITS[iteracao - 1].rotulos
    return [rotulos[i] if i < ate else None for i in range(N)]


def balao(texto, alvo, dx, dy, folga=22, tamanho=25):
    """Balão a (``dx``, ``dy``) pixels do alvo, com a seta parando a ``folga`` dele.

    O balão é mantido dentro do plano.
    """
    largura = escrever(texto, 0, 0, tamanho).width / px(1) + 30
    altura = tamanho * 1.9
    x = min(max(alvo[0] + dx, comp.PLANO_X + largura / 2 + 12),
            comp.PLANO_X + comp.PLANO_L - largura / 2 - 12)
    y = min(max(alvo[1] + dy, comp.PLANO_Y + altura / 2 + 12),
            comp.PLANO_Y + comp.PLANO_A - altura / 2 - 6)
    distancia = math.hypot(alvo[0] - x, alvo[1] - y)
    fator = folga / distancia
    ponta = (alvo[0] + (x - alvo[0]) * fator, alvo[1] + (y - alvo[1]) * fator)
    return seta_com_texto(texto, (x, y), ponta, tamanho)


class CenaKMeans(CenaBase):
    passos = PASSOS
    partes = [(0, N)]
    nomes_faixa = ["thread única"]
    nomes_a_direita = True

    def cenario(self, rotulos=None, centros_t=None, passo=None, pontos=True):
        """Monta o estado estático em que a cena começa."""
        self.plano = Plano(PONTOS)
        self.faixa = Faixa(N, self.partes, self.nomes_faixa, self.nomes_a_direita)
        rotulos = rotulos or [None] * N
        self.plano.pintar(rotulos)
        self.faixa.pintar(rotulos)
        self.add(self.plano.fundo, self.faixa.grupo())
        if pontos:
            self.add(self.plano.pontos)
        self.trilhas, self.marcadores, self.segmentos = VGroup(), VGroup(), VGroup()
        if centros_t is not None:
            self.trilhas = self.trilhas_de(centros_t)
            self.marcadores = self.marcar(centros_apos(centros_t))
            self.add(self.trilhas, self.marcadores)
        self.etapa = VGroup() if passo is None else etapa(passo + 1, self.passos[passo])
        self.add(self.etapa)

    def redesenhar(self):
        return [self.faixa.celulas, self.plano.pontos]

    def pos(self, p):
        return self.plano.pos(p)

    def marcar(self, posicoes):
        return VGroup(*[centro(self.pos(p), tema.CLUSTERS[c]) for c, p in enumerate(posicoes)])

    def trilhas_de(self, t):
        return VGroup(*[comp.trajetoria([self.pos(p) for p in h], tema.CLUSTERS[c])
                        for c, h in enumerate(historico(t))])

    def trocar_passo(self, passo):
        novo = etapa(passo + 1, self.passos[passo])
        antigo, self.etapa = self.etapa, novo
        return [FadeOut(antigo), FadeIn(novo)]

    def px(self, p):
        """Posição em pixels de um ponto do dataset."""
        return self.plano.pixels(p)

    def px_faixa(self, i):
        """Posição em pixels do topo da célula ``i`` da faixa."""
        return comp.FAIXA_X + (i + 0.5) * self.faixa.largura, comp.FAIXA_Y

    def pintar(self, i, r):
        cor = tema.CLUSTERS[r]
        return [self.plano.pontos[i].animate.set_fill(cor),
                self.faixa.celulas[i].animate.set_fill(cor, opacity=1)]

    def ligacao(self, i, c, t):
        """Linha do ponto ``i`` ao centro ``c`` depois de ``t`` iterações."""
        return linha(self.pos(PONTOS[i]), self.pos(centros_apos(t)[c]), tema.CLUSTERS[c])

    def distancias(self, i):
        """Linhas e pílulas com a distância do ponto ``i`` a cada centro inicial."""
        linhas, pilulas = VGroup(), VGroup()
        for c, q in enumerate(centros_apos(0)):
            a, b = self.plano.pixels(PONTOS[i]), self.plano.pixels(q)
            linhas.add(self.ligacao(i, c, 0))
            pilulas.add(valor_pilula(num(math.dist(PONTOS[i], q)), (a[0] + b[0]) / 2,
                                     (a[1] + b[1]) / 2, tema.CLUSTERS[c]))
        return linhas, pilulas

    def varredura(self, rotulos, de, ate, centros, anel, cursor, ligacao=None, extras=(),
                  ao_rotular=None):
        """Animações de uma thread rotulando os índices ``de`` .. ``ate - 1`` em ordem.

        O anel e o cursor ficam no ponto que está sendo calculado; os anteriores já
        receberam a cor, no plano e na faixa, no mesmo quadro.
        """
        posicoes = [self.pos(q) for q in centros]
        feitos = [de]

        def atualizar(_, alpha):
            alvo = de + int(alpha * (ate - de) + 1e-9)
            while feitos[0] < alvo:
                i = feitos[0]
                r = rotulos[i]
                self.plano.pontos[i].set_fill(tema.CLUSTERS[r])
                self.faixa.celulas[i].set_fill(tema.CLUSTERS[r], opacity=1)
                if ao_rotular:
                    ao_rotular(i, r)
                feitos[0] += 1
            atual = min(alvo, ate - 1)
            anel.move_to(self.pos(PONTOS[atual]))
            self.faixa.mover_cursor(cursor, atual)
            if ligacao is not None:
                ligacao.set_stroke(color=tema.CLUSTERS[rotulos[atual]])
                ligar(ligacao, self.pos(PONTOS[atual]), posicoes[rotulos[atual]])

        moveis = [cursor, *extras] + ([ligacao] if ligacao is not None else [])
        return [UpdateFromAlphaFunc(anel, atualizar)] + \
            [UpdateFromFunc(m, lambda m: m) for m in moveis]

    def mover_centros(self, t):
        """Animações dos centros da iteração ``t - 1`` para a ``t``, deixando o rastro."""
        self.segmentos = VGroup()
        animacoes = []
        for c in range(K):
            a, b = centros_apos(t - 1)[c], centros_apos(t)[c]
            if math.dist(a, b) > 1e-9:
                segmento = comp.trajetoria([self.pos(a), self.pos(b)], tema.CLUSTERS[c])
                self.segmentos.add(segmento)
                animacoes.append(Create(segmento))
            animacoes.append(self.marcadores[c].animate.move_to(self.pos(b)))
        return animacoes

    def fixar_trilhas(self, t):
        self.remove(self.trilhas, self.segmentos)
        self.trilhas = self.trilhas_de(t)
        self.add(self.trilhas)

    def linhas_media(self):
        """Linha de cada ponto até a média do seu cluster, e um alvo tracejado na média."""
        media = ITS[0].centros
        linhas = VGroup(*[
            VGroup(*[linha(self.pos(PONTOS[i]), self.pos(media[c]), tema.CLUSTERS[c], 1.6, 0.45)
                     for i in range(N) if ITS[0].rotulos[i] == c])
            for c in range(K)
        ])
        alvos = VGroup(*[
            DashedVMobject(Circle(radius=px(17), color=tema.CLUSTERS[c], stroke_width=5),
                           num_dashes=10).move_to(self.pos(media[c])).set_z_index(comp.Z_CENTRO)
            for c in range(K)
        ])
        return linhas, alvos


def marcas_de_mudanca(plano, visiveis=False):
    """Anel fino em volta dos pontos; aceso só nos que mudaram de cluster na iteração 2."""
    marcas = VGroup(*[plano.anel(i, raio=10, espessura=3) for i in range(N)])
    for i, marca in enumerate(marcas):
        aceso = visiveis and ITS[1].rotulos[i] != ITS[0].rotulos[i]
        marca.set_stroke(opacity=1 if aceso else 0)
    return marcas


# ---------------------------------------------------------------- cenas
class KO01Dataset(CenaKMeans):
    def construct(self):
        self.cenario(pontos=False)
        self.play(FadeIn(self.plano.pontos), run_time=1.5)
        self.wait(0.5)


def balao_primeiro(cena):
    return balao("1º centro: ponto sorteado", cena.px(SEMENTES[0]), 0, -120)


def balao_terceiro(cena):
    return balao("3º centro escolhido", cena.px(SEMENTES[2]), -40, -120)


class KO02PrimeiroCentro(CenaKMeans):
    def construct(self):
        self.cenario()
        self.tocar(*self.trocar_passo(0), run_time=0.8)
        self.wait(0.6)

        # "Sorteio": o anel passa por alguns pontos antes de parar no escolhido.
        sorteados = random.Random(7).sample(range(N), 7) + [EXECUCAO.sementes[0]]
        anel = self.plano.anel(sorteados[0])
        self.tocar(FadeIn(anel), run_time=0.3)
        for i in sorteados[1:]:
            self.tocar(anel.animate.move_to(self.pos(PONTOS[i])), run_time=0.3)
        self.wait(0.5)
        primeiro = self.marcar(SEMENTES)[0]
        self.tocar(FadeOut(anel), GrowFromCenter(primeiro), run_time=0.8)
        self.tocar(FadeIn(balao_primeiro(self)), run_time=0.5)
        self.wait(0.6)


class KO03DemaisCentros(CenaKMeans):
    def construct(self):
        self.cenario(passo=0)
        anterior = balao_primeiro(self)
        marcadores = self.marcar(SEMENTES)
        self.add(anterior, marcadores[0])
        self.tocar(FadeOut(anterior), run_time=0.5)
        self.wait(0.3)
        for c in (1, 2):
            linhas, mais_longe = self.linhas_d2(SEMENTES[:c])
            self.tocar(Create(linhas), run_time=1.6)
            explicacao = balao("linha mais forte: mais chance de ser sorteado",
                               self.px(mais_longe), 0, -110) if c == 1 else VGroup()
            self.tocar(FadeIn(explicacao), run_time=0.5)
            self.wait(1.0)
            anel = self.plano.anel(EXECUCAO.sementes[c], raio=16, espessura=6)
            self.tocar(Create(anel), run_time=0.6)
            self.wait(0.4)
            self.tocar(FadeOut(anel), FadeOut(linhas), FadeOut(explicacao),
                       GrowFromCenter(marcadores[c]), run_time=0.8)
            self.wait(0.4)
        self.tocar(FadeIn(balao_terceiro(self)), run_time=0.5)
        self.wait(0.5)

    def linhas_d2(self, escolhidos):
        """Linha de cada ponto ao centro mais próximo; mais forte quanto maior a distância².

        Devolve também o ponto mais distante, para o balão.
        """
        mais_perto = [min(range(len(escolhidos)),
                          key=lambda c: sim_kmeans.dist2(p, escolhidos[c])) for p in PONTOS]
        d2 = [sim_kmeans.dist2(p, escolhidos[c]) for p, c in zip(PONTOS, mais_perto)]
        maior = max(d2)
        linhas = VGroup(*[
            linha(self.pos(p), self.pos(escolhidos[c]), tema.CLUSTERS[c],
                  1.5 + 3.5 * d / maior, 0.10 + 0.80 * d / maior)
            for p, c, d in zip(PONTOS, mais_perto, d2) if d > 0
        ])
        return linhas, PONTOS[d2.index(maior)]


def balao_menor(cena):
    r = ITS[0].rotulos[0]
    a, b = cena.px(PONTOS[0]), cena.px(centros_apos(0)[r])
    alvo = (3 * a[0] + b[0]) / 4, (3 * a[1] + b[1]) / 4
    return balao("centróide mais próximo", alvo, 170, -100)


def balao_indice(cena):
    return balao("um índice de cada vez, em ordem", cena.px_faixa(2), 200, -80, folga=14)


class KO04Distancias(CenaKMeans):
    def construct(self):
        self.cenario(centros_t=0, passo=0)
        anterior = balao_terceiro(self)
        self.add(anterior)
        self.tocar(*self.trocar_passo(1), FadeOut(anterior), run_time=0.8)
        self.wait(0.4)

        anel, cursor = self.plano.anel(0), self.faixa.cursor(0)
        self.tocar(FadeIn(anel), FadeIn(cursor), run_time=0.6)
        self.wait(0.4)
        linhas, pilulas = self.distancias(0)
        for c in range(K):
            self.tocar(Create(linhas[c]), run_time=0.9)
            self.tocar(FadeIn(pilulas[c]), run_time=0.5)
            self.wait(0.5)

        r = ITS[0].rotulos[0]
        self.tocar(FadeIn(balao_menor(self)), run_time=0.6)
        self.wait(0.6)
        apagar = [linhas[c] for c in range(K) if c != r] + list(pilulas)
        self.tocar(*[FadeOut(m) for m in apagar], *self.pintar(0, r), run_time=0.9)
        self.wait(0.6)


class KO05PontoAPonto(CenaKMeans):
    def construct(self):
        r0 = ITS[0].rotulos[0]
        self.cenario(rotulos=parcial(1, 1), centros_t=0, passo=1)
        anterior = balao_menor(self)
        ligacao = self.ligacao(0, r0, 0)
        anel, cursor = self.plano.anel(0), self.faixa.cursor(0)
        self.add(anterior, ligacao, anel, cursor)
        indice = balao_indice(self)
        self.tocar(FadeOut(anterior), FadeIn(indice), run_time=0.8)
        self.wait(0.6)

        for i in range(1, UM_A_UM):
            r = ITS[0].rotulos[i]
            self.tocar(FadeOut(ligacao), anel.animate.move_to(self.pos(PONTOS[i])),
                       cursor.animate.move_to(self.faixa.posicao_cursor(i)), run_time=0.6)
            linhas, pilulas = self.distancias(i)
            self.tocar(*[Create(m) for m in linhas], *[FadeIn(m) for m in pilulas],
                       run_time=1.0)
            self.wait(0.8)
            apagar = [linhas[c] for c in range(K) if c != r] + list(pilulas)
            self.tocar(*[FadeOut(m) for m in apagar], *self.pintar(i, r), run_time=0.8)
            ligacao = linhas[r]
            self.wait(0.6)
        self.wait(0.4)


class KO06TodosOsPontos(CenaKMeans):
    def construct(self):
        ultimo = UM_A_UM - 1
        r = ITS[0].rotulos[ultimo]
        self.cenario(rotulos=parcial(1, UM_A_UM), centros_t=0, passo=1)
        ligacao = self.ligacao(ultimo, r, 0)
        anel, cursor = self.plano.anel(ultimo), self.faixa.cursor(ultimo)
        anterior = balao_indice(self)
        self.add(anterior, ligacao, anel, cursor)
        self.tocar(FadeOut(anterior), run_time=0.6)
        self.wait(0.3)

        self.tocar(*self.varredura(ITS[0].rotulos, UM_A_UM, N, centros_apos(0), anel, cursor,
                                   ligacao),
                   run_time=14, rate_func=linear)
        self.wait(0.4)
        self.tocar(FadeOut(anel), FadeOut(cursor), FadeOut(ligacao), run_time=0.6)
        self.wait(0.4)


def balao_media(cena):
    return balao("média do cluster: novo centro", cena.px(ITS[0].centros[0]), 130, -150)


class KO07Media(CenaKMeans):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=0, passo=1)
        self.tocar(*self.trocar_passo(2), run_time=0.8)
        self.wait(0.4)
        linhas, alvos = self.linhas_media()
        for c in range(K):
            self.tocar(Create(linhas[c]), GrowFromCenter(alvos[c]), run_time=1.2)
            if c == 0:
                self.tocar(FadeIn(balao_media(self)), run_time=0.6)
            self.wait(0.6)
        self.wait(0.4)


def balao_andou(cena):
    return balao("o centro vai até a média", cena.px(ITS[0].centros[2]), -60, -150)


class KO08MoveCentros(CenaKMeans):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=0, passo=2)
        anterior = balao_media(self)
        linhas, alvos = self.linhas_media()
        self.add(anterior, linhas, alvos)
        self.tocar(FadeOut(anterior), run_time=0.6)
        self.wait(0.3)
        self.tocar(*self.mover_centros(1), FadeOut(alvos), run_time=2.0)
        self.fixar_trilhas(1)
        self.wait(0.4)
        self.tocar(FadeOut(linhas), run_time=0.8)
        self.tocar(FadeIn(balao_andou(self)), run_time=0.6)
        self.wait(0.6)


def balao_mudou(cena):
    return balao("mudou de cluster", cena.px(PONTOS[MUDARAM[0]]), 0, -120, folga=16)


class KO09Iteracao2(CenaKMeans):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=1, passo=2)
        anterior = balao_andou(self)
        self.add(anterior)
        self.tocar(*self.trocar_passo(3), FadeOut(anterior), run_time=0.8)
        self.wait(0.4)

        rotulos = ITS[1].rotulos
        anel, cursor = self.plano.anel(0), self.faixa.cursor(0)
        ligacao = self.ligacao(0, rotulos[0], 1)
        self.tocar(FadeIn(anel), FadeIn(cursor), FadeIn(ligacao), run_time=0.6)
        marcas = marcas_de_mudanca(self.plano)
        self.add(marcas)

        def mudou(i, r):
            if r != ITS[0].rotulos[i]:
                marcas[i].set_stroke(opacity=1)

        self.tocar(*self.varredura(rotulos, 0, N, centros_apos(1), anel, cursor, ligacao,
                                   [marcas], mudou),
                   run_time=10, rate_func=linear)
        self.tocar(FadeOut(anel), FadeOut(cursor), FadeOut(ligacao), run_time=0.6)
        self.tocar(FadeIn(balao_mudou(self)), run_time=0.6)
        self.wait(0.8)
        self.tocar(*self.mover_centros(2), run_time=1.6)
        self.fixar_trilhas(2)
        self.wait(0.6)


def balao_convergiu(cena):
    return balao(f"centros parados: convergiu na iteração {len(ITS)}",
                 cena.px(ITS[-1].centros[1]), -80, -150)


class KO10Convergencia(CenaKMeans):
    def construct(self):
        self.cenario(rotulos=ITS[1].rotulos, centros_t=2, passo=3)
        marcas = marcas_de_mudanca(self.plano, visiveis=True)
        anterior = balao_mudou(self)
        self.add(marcas, anterior)
        self.tocar(FadeOut(marcas), FadeOut(anterior), run_time=0.8)
        self.wait(0.6)

        anel, cursor = self.plano.anel(0), self.faixa.cursor(0)
        self.tocar(FadeIn(anel), FadeIn(cursor), run_time=0.4)
        for t in range(3, len(ITS) + 1):
            self.tocar(*self.varredura(ITS[t - 1].rotulos, 0, N, centros_apos(t - 1),
                                       anel, cursor),
                       run_time=2.0, rate_func=linear)
            self.tocar(*self.mover_centros(t), run_time=0.9)
            self.fixar_trilhas(t)
            self.wait(0.3)
        self.tocar(FadeOut(anel), FadeOut(cursor), run_time=0.4)
        self.tocar(FadeIn(balao_convergiu(self)), run_time=0.8)
        self.wait(0.6)


class KO11ExecucaoCompleta(CenaKMeans):
    """Execução inteira, sem pausas, para revisar o algoritmo de uma vez."""

    def construct(self):
        self.cenario()
        self.wait(0.6)

        self.marcadores = self.marcar(SEMENTES)
        self.tocar(*self.trocar_passo(0), run_time=0.3)
        self.tocar(LaggedStart(*[GrowFromCenter(m) for m in self.marcadores], lag_ratio=0.6),
                   run_time=1.5)
        anel, cursor = self.plano.anel(0), self.faixa.cursor(0)
        for t in range(1, len(ITS) + 1):
            self.tocar(*self.trocar_passo(1), FadeIn(anel), FadeIn(cursor), run_time=0.3)
            self.tocar(*self.varredura(ITS[t - 1].rotulos, 0, N, centros_apos(t - 1),
                                       anel, cursor),
                       run_time=3.5 if t == 1 else 2.2, rate_func=linear)
            self.tocar(*self.trocar_passo(2), FadeOut(anel), FadeOut(cursor), run_time=0.3)
            self.tocar(*self.mover_centros(t), run_time=1.0)
            self.fixar_trilhas(t)
        self.tocar(*self.trocar_passo(3), run_time=0.4)
        self.tocar(FadeIn(balao_convergiu(self)), run_time=0.6)
        self.wait(1.0)


CENAS = [
    ("KO", 1, "dataset", KO01Dataset),
    ("KO", 2, "primeiro_centro", KO02PrimeiroCentro),
    ("KO", 3, "demais_centros", KO03DemaisCentros),
    ("KO", 4, "distancias_de_um_ponto", KO04Distancias),
    ("KO", 5, "ponto_a_ponto", KO05PontoAPonto),
    ("KO", 6, "todos_os_pontos", KO06TodosOsPontos),
    ("KO", 7, "media", KO07Media),
    ("KO", 8, "move_centros", KO08MoveCentros),
    ("KO", 9, "iteracao_2", KO09Iteracao2),
    ("KO", 10, "convergencia", KO10Convergencia),
    ("KO", 11, "execucao_completa", KO11ExecucaoCompleta),
]
