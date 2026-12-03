"""Bloco DO: DBSCAN original (DBSCANClassico), passo a passo.

Mesmo layout dos blocos de k-means: plano, faixa de índices, número da etapa e balões.
As cenas reproduzem os eventos de ``sim_dbscan.classico`` na ordem do Java: o cursor
da faixa marca o laço externo (i); o círculo de raio eps marca a consulta atual; um
anel fino marca os pontos que estão na fila do cluster em expansão.
"""
import math

from manim import (
    Circle, Create, FadeIn, FadeOut, Line, UpdateFromAlphaFunc, UpdateFromFunc, VGroup,
    linear,
)

import componentes as comp
import dataset
import sim_dbscan
import tema
from cenas_kmeans import balao
from componentes import CenaBase, Faixa, Plano, etapa
from tema import ponto, px

PONTOS, PARAMETROS = dataset.carregar()
EPS, MIN_PTS = PARAMETROS["eps"], PARAMETROS["minPts"]
N = len(PONTOS)
ROTULOS, EVENTOS = sim_dbscan.classico(PONTOS, EPS, MIN_PTS)
PAR = sim_dbscan.paralelo(PONTOS, EPS, MIN_PTS, 2)
assert PAR.rotulos == ROTULOS
NUCLEO = PAR.nucleo
RUIDO = sim_dbscan.RUIDO
COR_RUIDO = tema.CINZA
PASSOS = ["Raio eps e minPts", "Núcleo, borda e ruído", "Percorrer os índices",
          "Expandir pela fila", "Demais clusters"]


def indice_evento(tipo, ponto_=None):
    return next(k for k, e in enumerate(EVENTOS)
                if e[0] == tipo and (ponto_ is None or e[1] == ponto_))


PRIMEIRO_CLUSTER = indice_evento("cluster")
RESGATE = indice_evento("resgata")
RESGATADO = EVENTOS[RESGATE][1]
FIM_CLUSTER_0 = next(k for k, e in enumerate(EVENTOS)
                     if k > PRIMEIRO_CLUSTER and e[0] in ("cluster", "ruido"))


def num(valor):
    return f"{valor:g}".replace(".", ",")


def vizinhos(i):
    return sim_dbscan.vizinhos(PONTOS, i, EPS)


def exemplos():
    """Um núcleo, uma borda e um ruído para a cena de definições."""
    centro_ = (sum(p[0] for p in PONTOS) / N, sum(p[1] for p in PONTOS) / N)
    nucleos = [i for i in range(N) if NUCLEO[i]]
    nucleo = min(nucleos, key=lambda i: (abs(len(vizinhos(i)) - 6), i))
    bordas = [i for i in range(N) if not NUCLEO[i] and ROTULOS[i] != RUIDO]
    borda = min(bordas, key=lambda i: math.dist(PONTOS[i], centro_))
    ruidos = [i for i in range(N) if ROTULOS[i] == RUIDO and 12 < PONTOS[i][0] < 138
              and 8 < PONTOS[i][1] < 46]
    # o mais isolado dos núcleos, para o exemplo não encostar nos outros
    ruido = max(ruidos, key=lambda i: min(math.dist(PONTOS[i], PONTOS[j]) for j in nucleos))
    return nucleo, borda, ruido


# ---------------------------------------------------------------- estado
class Estado:
    """Rótulos e fila depois de aplicar os ``k`` primeiros eventos."""

    def __init__(self, k=0):
        self.rotulos = [None] * N
        self.fila = set()
        self.atual = None  # ponto da última consulta
        self.externo = 0  # i do laço externo
        self.anterior = None
        for e in EVENTOS[:k]:
            self.aplicar(e)

    def aplicar(self, e):
        tipo = e[0]
        if tipo == "consulta":
            i = e[1]
            if self.anterior != ("rotula", i):  # consulta do laço externo
                self.externo = i
                self.fila.clear()
            self.atual = i
        elif tipo == "ruido":
            self.rotulos[e[1]] = RUIDO
        elif tipo == "cluster":
            self.rotulos[e[1]] = e[2]
        elif tipo == "fila":
            self.fila.add(e[1])
        elif tipo in ("rotula", "resgata"):
            self.rotulos[e[1]] = e[2]
            self.fila.discard(e[1])
        self.anterior = (tipo, e[1])


# ---------------------------------------------------------------- peças
def xis(posicao, tamanho=9, cor=tema.TINTA):
    a, b = px(tamanho), px(tamanho)
    return VGroup(
        Line(posicao + [-a, -b, 0], posicao + [a, b, 0], color=cor, stroke_width=4),
        Line(posicao + [-a, b, 0], posicao + [a, -b, 0], color=cor, stroke_width=4),
    ).set_z_index(comp.Z_PONTO)


def circulo_eps(posicao):
    return Circle(radius=px(EPS * comp.ESCALA), color=tema.VERDE, stroke_width=4) \
        .set_fill(tema.VERDE_CLARO, opacity=0.35).move_to(posicao).set_z_index(comp.Z_LINHA)


class CenaDBSCAN(CenaBase):
    passos = PASSOS
    partes = [(0, N)]
    nomes_faixa = ["thread única"]
    nomes_a_direita = True

    def cenario(self, k=0, passo=None, pontos=True):
        self.estado = Estado(k)
        self.plano = Plano(PONTOS)
        self.faixa = Faixa(N, self.partes, self.nomes_faixa, self.nomes_a_direita)
        self.xs = VGroup(*[xis(self.pos(p)) for p in PONTOS])
        self.fila = VGroup(*[self.plano.anel(i, tema.TINTA, raio=10, espessura=3)
                             for i in range(N)])
        self.mostrar_estado()
        self.add(self.plano.fundo, self.faixa.grupo())
        if pontos:
            self.add(self.plano.pontos, self.xs, self.fila)
        self.etapa = VGroup() if passo is None else etapa(passo + 1, self.passos[passo])
        self.add(self.etapa)

    def redesenhar(self):
        return [self.faixa.celulas, self.plano.pontos, self.xs, self.fila]

    def pos(self, p):
        return self.plano.pos(p)

    def px(self, i):
        return self.plano.pixels(PONTOS[i])

    def pintar_ponto(self, i, r):
        ponto_, celula, x = self.plano.pontos[i], self.faixa.celulas[i], self.xs[i]
        if r is None:
            ponto_.set_fill(tema.SEM_ROTULO, opacity=1)
            celula.set_fill(opacity=0.0)
            x.set_stroke(opacity=0)
        elif r == RUIDO:
            ponto_.set_fill(opacity=0)
            celula.set_fill(COR_RUIDO, opacity=1)
            x.set_stroke(opacity=1)
        else:
            ponto_.set_fill(tema.CLUSTERS[r], opacity=1)
            celula.set_fill(tema.CLUSTERS[r], opacity=1)
            x.set_stroke(opacity=0)

    def mostrar_estado(self):
        for i in range(N):
            self.pintar_ponto(i, self.estado.rotulos[i])
            self.fila[i].set_stroke(opacity=1 if i in self.estado.fila else 0)

    def trocar_passo(self, passo, nome=None):
        novo = etapa(passo + 1, nome or self.passos[passo])
        antigo, self.etapa = self.etapa, novo
        return [FadeOut(antigo), FadeIn(novo)]

    def reproduzir(self, de, ate, run_time, circulo=None, anel=None, cursor=None, extras=(),
                   ao_aplicar=None):
        """Animações dos eventos ``de`` .. ``ate - 1``, distribuídos no tempo."""
        feitos = [de]
        moveis = [m for m in (circulo, anel, cursor) if m is not None]

        def atualizar(_, alpha):
            alvo = de + int(alpha * (ate - de) + 1e-9)
            while feitos[0] < alvo:
                e = EVENTOS[feitos[0]]
                antes = set(self.estado.fila)
                self.estado.aplicar(e)
                for i in antes - self.estado.fila:
                    self.fila[i].set_stroke(opacity=0)
                if e[0] == "fila":
                    self.fila[e[1]].set_stroke(opacity=1)
                if e[0] in ("ruido", "cluster", "rotula", "resgata"):
                    self.pintar_ponto(e[1], self.estado.rotulos[e[1]])
                if ao_aplicar:
                    ao_aplicar(feitos[0], e)
                feitos[0] += 1
            if self.estado.atual is not None:
                if circulo is not None:
                    circulo.move_to(self.pos(PONTOS[self.estado.atual]))
                if anel is not None:
                    anel.move_to(self.pos(PONTOS[self.estado.atual]))
            if cursor is not None:
                self.faixa.mover_cursor(cursor, self.estado.externo)

        return [UpdateFromAlphaFunc(moveis[0], atualizar, run_time=run_time)] + \
            [UpdateFromFunc(m, lambda m: m, run_time=run_time) for m in (*moveis[1:], *extras)]

    def marcadores_consulta(self, i):
        circulo = circulo_eps(self.pos(PONTOS[i]))
        anel = self.plano.anel(i)
        cursor = self.faixa.cursor(self.estado.externo)
        return circulo, anel, cursor


# ---------------------------------------------------------------- cenas
NUC, BOR, RUI = exemplos()


def balao_eps(cena):
    x, y = cena.px(NUC)
    return balao(f"eps = {num(EPS)}", (x + EPS * comp.ESCALA * 0.71, y - EPS * comp.ESCALA * 0.71),
                 150, -90, folga=6)


def balao_minpts(cena):
    return balao(f"minPts = {MIN_PTS}: o próprio ponto conta", cena.px(NUC), -260, 110)


class DO01Vizinhanca(CenaDBSCAN):
    def construct(self):
        self.cenario(pontos=False)
        self.play(FadeIn(self.plano.pontos), run_time=1.2)
        self.add(self.xs, self.fila)
        self.tocar(*self.trocar_passo(0), run_time=0.6)
        self.wait(0.3)
        circulo = circulo_eps(self.pos(PONTOS[NUC]))
        anel = self.plano.anel(NUC)
        self.tocar(FadeIn(anel), Create(circulo), run_time=1.0)
        self.tocar(FadeIn(balao_eps(self)), run_time=0.5)
        self.wait(0.8)
        dentro = VGroup(*[self.plano.anel(j, tema.VERDE_ESCURO, raio=10, espessura=3)
                          for j in vizinhos(NUC)])
        self.tocar(FadeIn(dentro), FadeIn(balao_minpts(self)), run_time=0.8)
        self.wait(1.0)


def tipo_exemplo(cena, i, texto, dx, dy):
    return VGroup(circulo_eps(cena.pos(PONTOS[i])), cena.plano.anel(i),
                  balao(texto, cena.px(i), dx, dy, folga=24))


def tipos_exemplos(cena):
    """Os três exemplos (núcleo, borda e ruído); o balão do ruído vai por baixo."""
    return VGroup(
        tipo_exemplo(cena, NUC, f"núcleo: {len(vizinhos(NUC))} pontos no raio", 0, -120),
        tipo_exemplo(cena, BOR, "borda: menos de 4, mas perto de um núcleo", 0, 120),
        tipo_exemplo(cena, RUI, "ruído: menos de 4 e sem núcleo perto", 0, 110),
    )


class DO02Tipos(CenaDBSCAN):
    def construct(self):
        self.cenario(passo=0)
        anterior = VGroup(circulo_eps(self.pos(PONTOS[NUC])), self.plano.anel(NUC),
                          balao_eps(self), balao_minpts(self),
                          *[self.plano.anel(j, tema.VERDE_ESCURO, raio=10, espessura=3)
                            for j in vizinhos(NUC)])
        self.add(anterior)
        self.tocar(*self.trocar_passo(1), FadeOut(anterior), run_time=0.8)
        self.wait(0.3)
        tipos = tipos_exemplos(self)
        marca_ruido = xis(self.pos(PONTOS[RUI]))
        for i, t in zip((NUC, BOR, RUI), tipos):
            if ROTULOS[i] == RUIDO:
                mudar = [self.plano.pontos[i].animate.set_fill(opacity=0), FadeIn(marca_ruido)]
            else:
                mudar = [self.plano.pontos[i].animate.set_fill(tema.CLUSTERS[ROTULOS[i]])]
            self.tocar(FadeIn(t), *mudar, run_time=0.9)
            self.wait(1.4)


def balao_provisorio(cena):
    return balao("ruído por enquanto", cena.px(0), 0, -110, folga=16)


def balao_comeca(cena):
    i = EVENTOS[PRIMEIRO_CLUSTER][1]
    return balao("núcleo: começa um cluster", cena.px(i), 0, -120, folga=20)


class DO03Percorrer(CenaDBSCAN):
    def construct(self):
        self.cenario(passo=1)
        tipos, marca_ruido = tipos_exemplos(self), xis(self.pos(PONTOS[RUI]))
        for i in (NUC, BOR, RUI):
            if ROTULOS[i] == RUIDO:
                self.plano.pontos[i].set_fill(opacity=0)
            else:
                self.plano.pontos[i].set_fill(tema.CLUSTERS[ROTULOS[i]])
        self.add(tipos, marca_ruido)
        self.tocar(*self.trocar_passo(2), FadeOut(tipos), FadeOut(marca_ruido),
                   *[self.plano.pontos[i].animate.set_fill(tema.SEM_ROTULO, opacity=1)
                     for i in (NUC, BOR, RUI)], run_time=0.8)
        self.wait(0.3)
        circulo, anel, cursor = self.marcadores_consulta(0)
        self.tocar(FadeIn(cursor), FadeIn(anel), Create(circulo), run_time=0.8)
        self.wait(0.8)
        # ruído provisório do índice 0
        self.tocar(*self.reproduzir(1, 2, 0.6, circulo, anel, cursor))
        provisorio = balao_provisorio(self)
        self.tocar(FadeIn(provisorio), run_time=0.5)
        self.wait(1.2)
        self.tocar(*self.reproduzir(2, 3, 0.8, circulo, anel, cursor), FadeOut(provisorio))
        self.wait(0.8)
        self.tocar(*self.reproduzir(3, PRIMEIRO_CLUSTER + 1, 0.6, circulo, anel, cursor))
        self.tocar(FadeIn(balao_comeca(self)), run_time=0.5)
        self.wait(1.0)
        fim = PRIMEIRO_CLUSTER + 1
        while EVENTOS[fim][0] == "fila":
            fim += 1
        self.tocar(*self.reproduzir(PRIMEIRO_CLUSTER + 1, fim, 0.8, circulo, anel, cursor))
        self.wait(0.6)


FIM_DO03 = next(k for k in range(PRIMEIRO_CLUSTER + 1, len(EVENTOS))
                if EVENTOS[k][0] != "fila")


def com_marcadores(cena, k):
    """Recria o círculo, o anel e o cursor como estavam depois do evento ``k - 1``."""
    circulo, anel, cursor = cena.marcadores_consulta(cena.estado.atual or 0)
    cena.add(circulo, anel, cursor)
    return circulo, anel, cursor


def balao_fila(cena):
    i = sorted(cena.estado.fila)[-1]
    return balao("na fila: vizinhos do núcleo", cena.px(i), 120, -110, folga=14)


class DO04Expandir(CenaDBSCAN):
    def construct(self):
        self.cenario(FIM_DO03, passo=2)
        circulo, anel, cursor = com_marcadores(self, FIM_DO03)
        anterior = balao_comeca(self)
        self.add(anterior)
        fila = balao_fila(self)
        self.tocar(*self.trocar_passo(3), FadeOut(anterior), FadeIn(fila), run_time=0.8)
        self.wait(1.4)
        self.tocar(FadeOut(fila), run_time=0.4)
        self.tocar(*self.reproduzir(FIM_DO03, FIM_CLUSTER_0, 14, circulo, anel, cursor),
                   rate_func=linear)
        self.wait(0.4)
        completo = balao("fila vazia: cluster completo", self.px(EVENTOS[PRIMEIRO_CLUSTER][1]),
                         0, -130, folga=20)
        self.tocar(FadeIn(completo), run_time=0.5)
        self.wait(1.0)


def balao_resgate(cena):
    return balao("o ruído do índice 0 vira borda", cena.px(RESGATADO), 0, -120, folga=16)


class DO05DemaisClusters(CenaDBSCAN):
    def construct(self):
        self.cenario(FIM_CLUSTER_0, passo=3)
        circulo, anel, cursor = com_marcadores(self, FIM_CLUSTER_0)
        anterior = balao("fila vazia: cluster completo", self.px(EVENTOS[PRIMEIRO_CLUSTER][1]),
                         0, -130, folga=20)
        self.add(anterior)
        self.tocar(*self.trocar_passo(4), FadeOut(anterior), run_time=0.8)
        self.wait(0.3)
        self.tocar(*self.reproduzir(FIM_CLUSTER_0, RESGATE, 14, circulo, anel, cursor),
                   rate_func=linear)
        self.tocar(*self.reproduzir(RESGATE, RESGATE + 1, 0.6, circulo, anel, cursor))
        self.tocar(FadeIn(balao_resgate(self)), run_time=0.5)
        self.wait(1.5)


def balao_ruido_final(cena):
    ruidos = [i for i in range(N) if ROTULOS[i] == RUIDO]
    return balao(f"{len(ruidos)} pontos ficam como ruído", cena.px(RUI), 0, -120, folga=16)


class DO06Final(CenaDBSCAN):
    def construct(self):
        self.cenario(RESGATE + 1, passo=4)
        circulo, anel, cursor = com_marcadores(self, RESGATE + 1)
        anterior = balao_resgate(self)
        self.add(anterior)
        self.tocar(FadeOut(anterior), run_time=0.5)
        self.tocar(*self.reproduzir(RESGATE + 1, len(EVENTOS), 7, circulo, anel, cursor),
                   rate_func=linear)
        self.tocar(FadeOut(circulo), FadeOut(anel), FadeOut(cursor), run_time=0.5)
        self.tocar(FadeIn(balao_ruido_final(self)), run_time=0.5)
        self.wait(1.2)


class DO07ExecucaoCompleta(CenaDBSCAN):
    """Execução inteira, sem pausas."""

    def construct(self):
        self.cenario()
        self.wait(0.5)
        circulo, anel, cursor = self.marcadores_consulta(0)
        self.tocar(*self.trocar_passo(2), FadeIn(circulo), FadeIn(anel), FadeIn(cursor),
                   run_time=0.5)
        passo_atual = [2]

        def ao_aplicar(_, e):
            novo = 3 if e[0] == "cluster" else 2 if e[0] == "ruido" else passo_atual[0]
            if novo != passo_atual[0]:
                passo_atual[0] = novo
                self.etapa.become(etapa(novo + 1, PASSOS[novo]))

        self.tocar(*self.reproduzir(0, len(EVENTOS), 22, circulo, anel, cursor,
                                    [self.etapa], ao_aplicar),
                   rate_func=linear)
        self.tocar(FadeOut(circulo), FadeOut(anel), FadeOut(cursor), run_time=0.5)
        self.tocar(FadeIn(balao(f"{max(ROTULOS) + 1} clusters e "
                                f"{ROTULOS.count(RUIDO)} pontos de ruído", self.px(RUI), 0,
                                -120, folga=16)), run_time=0.5)
        self.wait(1.2)


CENAS = [
    ("DO", 1, "vizinhanca", DO01Vizinhanca),
    ("DO", 2, "nucleo_borda_ruido", DO02Tipos),
    ("DO", 3, "percorrer", DO03Percorrer),
    ("DO", 4, "expandir", DO04Expandir),
    ("DO", 5, "demais_clusters", DO05DemaisClusters),
    ("DO", 6, "final", DO06Final),
    ("DO", 7, "execucao_completa", DO07ExecucaoCompleta),
]
