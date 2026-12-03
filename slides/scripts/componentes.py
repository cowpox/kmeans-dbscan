"""Peças visuais comuns: plano dos pontos, faixa de índices, rótulo da etapa e setas.

Layout em pixels da mídia (1664 x 736): o plano ocupa a largura toda, com o rótulo
da etapa no canto superior esquerdo; a faixa de índices fica embaixo. As explicações
de cada passo são faladas na apresentação; na tela ficam só balões com setas.

Camadas (z_index) no plano: linhas 1, trajetórias 2, pontos 3, anel e cursor 4,
centros 5, balões 6. Para a ordem valer durante as animações, as cenas redesenham
o plano inteiro a cada quadro (ver ``CenaBase.tocar``).
"""
import numpy as np
from manim import (
    LEFT, RIGHT, Arrow, Circle, FadeIn, Line, Rectangle, RoundedRectangle, Scene, Triangle,
    UpdateFromFunc, VGroup, VMobject,
)

import tema
from dataset import ALTURA as DOMINIO_A, LARGURA as DOMINIO_L
from tema import ponto, px

ESCALA = 11.0  # pixels por unidade do dataset
PLANO_L, PLANO_A = DOMINIO_L * ESCALA, DOMINIO_A * ESCALA
PLANO_X, PLANO_Y = (tema.LARGURA - PLANO_L) / 2, 2

FAIXA_X, FAIXA_Y = PLANO_X, 676  # topo das células
FAIXA_L, FAIXA_A = PLANO_L, 34

RAIO_PONTO = 6.0
Z_LINHA, Z_TRILHA, Z_PONTO, Z_ANEL, Z_CENTRO, Z_BALAO = 1, 2, 3, 4, 5, 6

# Quadros parados no fim de cada trecho, depois que o balão aparece.
PAUSA_ANTES_DO_CORTE = 0.5


def retangulo(x, y, largura, altura, cor=tema.BRANCO, borda=None, raio=0, espessura=2,
              opacidade=1.0):
    """Retângulo dado em pixels pelo canto superior esquerdo."""
    classe = RoundedRectangle if raio else Rectangle
    extra = {"corner_radius": px(raio)} if raio else {}
    forma = classe(width=px(largura), height=px(altura), **extra)
    forma.set_fill(cor, opacity=opacidade)
    forma.set_stroke(borda or cor, width=espessura if borda else 0)
    return forma.move_to(ponto(x + largura / 2, y + altura / 2))


def escrever(conteudo, x, y, tamanho=26, cor=tema.TEXTO, peso="NORMAL",
             fonte=tema.FONTE_TEXTO, alinhar="esquerda"):
    """Texto cujo centro vertical fica em ``y``; ``x`` é a borda ou o centro."""
    mob = tema.texto(conteudo, tamanho, cor, peso, fonte)
    if alinhar == "esquerda":
        mob.move_to(ponto(x, y), aligned_edge=LEFT)
    elif alinhar == "direita":
        mob.move_to(ponto(x, y), aligned_edge=RIGHT)
    else:
        mob.move_to(ponto(x, y))
    return mob


def rotulo(conteudo, x, y, cor=tema.VERDE_TXT, tamanho=24, alinhar="esquerda"):
    return escrever(conteudo.upper(), x, y, tamanho, cor, "BOLD", tema.FONTE_ROTULO, alinhar)


def ligar(linha, a, b):
    """Reposiciona uma linha; some se os extremos coincidem."""
    if np.linalg.norm(a - b) < 1e-6:
        linha.set_stroke(opacity=0)
        return linha
    linha.set_stroke(opacity=1)
    return linha.put_start_and_end_on(a, b)


def linha(a, b, cor, espessura=4, opacidade=1.0):
    return Line(a, b, color=cor, stroke_width=espessura, stroke_opacity=opacidade) \
        .set_z_index(Z_LINHA)


class Plano:
    """O plano cartesiano com os pontos do dataset."""

    def __init__(self, pontos):
        self.dados = pontos
        self.fundo = VGroup(
            retangulo(PLANO_X, PLANO_Y, PLANO_L, PLANO_A, tema.BRANCO, tema.LINHA, 18, 3)
        )
        for gx in range(10, int(DOMINIO_L), 10):
            x = PLANO_X + gx * ESCALA
            self.fundo.add(self._grade((x, PLANO_Y + 8), (x, PLANO_Y + PLANO_A - 8)))
        for gy in range(10, int(DOMINIO_A), 10):
            y = PLANO_Y + gy * ESCALA
            self.fundo.add(self._grade((PLANO_X + 8, y), (PLANO_X + PLANO_L - 8, y)))
        self.pontos = VGroup(*[
            Circle(radius=px(RAIO_PONTO), stroke_width=0)
            .set_fill(tema.SEM_ROTULO, opacity=1).move_to(self.pos(p))
            for p in pontos
        ]).set_z_index(Z_PONTO)

    @staticmethod
    def _grade(a, b):
        return Line(ponto(*a), ponto(*b), stroke_width=3, color="#eef3f0")

    def pixels(self, p):
        """Coordenada do dataset para pixels (y do dataset cresce para cima)."""
        return PLANO_X + p[0] * ESCALA, PLANO_Y + PLANO_A - p[1] * ESCALA

    def pos(self, p):
        return ponto(*self.pixels(p))

    def pintar(self, rotulos):
        for mob, r in zip(self.pontos, rotulos):
            mob.set_fill(tema.SEM_ROTULO if r is None else tema.CLUSTERS[r])

    def anel(self, i, cor=tema.TINTA, raio=13, espessura=5):
        anel = Circle(radius=px(raio), color=cor, stroke_width=espessura).set_z_index(Z_ANEL)
        return anel.move_to(self.pos(self.dados[i]))


def centro(posicao, cor):
    """Marcador de centróide: disco colorido com contorno escuro e cruz branca."""
    disco = Circle(radius=px(17)).set_fill(cor, opacity=1).set_stroke(tema.TINTA, width=6)
    cruz = VGroup(
        Line(LEFT * px(8), RIGHT * px(8), color=tema.BRANCO, stroke_width=5),
        Line(LEFT * px(8), RIGHT * px(8), color=tema.BRANCO, stroke_width=5).rotate(1.5707963),
    )
    return VGroup(disco, cruz).move_to(posicao).set_z_index(Z_CENTRO)


class Faixa:
    """Os índices do dataset em linha, divididos entre as threads, com um cursor cada."""

    def __init__(self, n, faixas, nomes, nomes_a_direita=True):
        self.n = n
        self.faixas = faixas
        self.largura = FAIXA_L / n
        self.fundo = VGroup()
        self.nomes = VGroup()
        for t, ((inicio, fim), nome) in enumerate(zip(faixas, nomes)):
            x = FAIXA_X + inicio * self.largura
            largura = (fim - inicio) * self.largura
            self.fundo.add(retangulo(x, FAIXA_Y, largura - 3, FAIXA_A, tema.FAIXAS[t % 4]))
            if nomes_a_direita:
                self.nomes.add(rotulo(nome, x + largura - 8, FAIXA_Y - 18, tema.TINTA, 22,
                                      alinhar="direita"))
            else:
                self.nomes.add(rotulo(nome, x + 4, FAIXA_Y - 18, tema.TINTA, 22))
        self.celulas = VGroup(*[
            retangulo(FAIXA_X + i * self.largura + 1.5, FAIXA_Y + 6,
                      self.largura - 3.5, FAIXA_A - 12, tema.BRANCO, opacidade=0.0)
            for i in range(n)
        ])

    def grupo(self):
        return VGroup(self.fundo, self.celulas, self.nomes)

    def pintar(self, rotulos):
        for celula, r in zip(self.celulas, rotulos):
            if r is None:
                celula.set_fill(opacity=0.0)
            else:
                celula.set_fill(tema.CLUSTERS[r], opacity=1.0)

    def cursor(self, indice):
        seta = Triangle().set_fill(tema.TINTA, opacity=1).set_stroke(width=0)
        seta.stretch_to_fit_width(px(18)).stretch_to_fit_height(px(13))
        return self.mover_cursor(seta, indice).set_z_index(Z_ANEL)

    def posicao_cursor(self, indice):
        return ponto(FAIXA_X + (indice + 0.5) * self.largura, FAIXA_Y + FAIXA_A + 9)

    def mover_cursor(self, cursor, indice):
        return cursor.move_to(self.posicao_cursor(indice))


def etapa(numero, nome):
    """Número e nome da etapa atual, no canto superior esquerdo do plano."""
    x, y = PLANO_X + 18, PLANO_Y + 18
    circulo = Circle(radius=px(19)).set_fill(tema.VERDE, opacity=1).set_stroke(width=0)
    circulo.move_to(ponto(x + 33, y + 28))
    numero = escrever(str(numero), x + 33, y + 28, 24, tema.BRANCO, "BOLD", alinhar="centro")
    texto = escrever(nome, x + 64, y + 28, 30, tema.TINTA, "BOLD")
    largura = 64 + texto.width / px(1) + 22
    fundo = retangulo(x, y, largura, 56, tema.VERDE_FUNDO, tema.VERDE_BORDA, 28, 3)
    return VGroup(fundo, circulo, numero, texto).set_z_index(Z_BALAO)


def valor_pilula(conteudo, x, y, cor):
    """Número em pílula branca com borda colorida, para escrever sobre o plano."""
    mob = escrever(conteudo, x, y, 22, tema.TINTA, "BOLD", alinhar="centro")
    largura = mob.width / px(1) + 22
    fundo = retangulo(x - largura / 2, y - 17, largura, 34, tema.BRANCO, cor, 10, 3)
    return VGroup(fundo, mob).set_z_index(Z_BALAO)


def seta_com_texto(texto, de, ate, tamanho=25):
    """Seta de um balão de texto (centro ``de``, em pixels) até ``ate``."""
    mob = escrever(texto, de[0], de[1], tamanho, tema.TINTA, "BOLD", alinhar="centro")
    largura = mob.width / px(1) + 30
    altura = tamanho * 1.9
    balao = retangulo(de[0] - largura / 2, de[1] - altura / 2, largura, altura,
                      tema.AMBAR_FUNDO, tema.AMBAR, 12, 3)
    dx, dy = ate[0] - de[0], ate[1] - de[1]
    # Parte da borda do balão, na direção do alvo.
    fator = min(largura / 2 / abs(dx) if dx else 9e9, altura / 2 / abs(dy) if dy else 9e9)
    inicio = (de[0] + dx * fator, de[1] + dy * fator)
    seta = Arrow(ponto(*inicio), ponto(*ate), buff=0, color=tema.AMBAR_TXT, stroke_width=6,
                 max_tip_length_to_length_ratio=0.25, max_stroke_width_to_length_ratio=20,
                 tip_length=px(20))
    grupo = VGroup(seta, balao, mob).set_z_index(Z_BALAO)
    grupo.e_balao = True
    return grupo


def trajetoria(posicoes, cor):
    """Linha pelas posições anteriores de um centro, com uma marca em cada uma."""
    grupo = VGroup()
    if len(posicoes) < 2:
        return grupo
    caminho = VMobject(color=cor, stroke_width=4)
    caminho.set_points_as_corners(posicoes)
    grupo.add(caminho)
    for p in posicoes[:-1]:
        grupo.add(Circle(radius=px(7), color=cor, stroke_width=4)
                  .set_fill(tema.BRANCO, opacity=1).move_to(p))
    return grupo.set_z_index(Z_TRILHA)


class CenaBase(Scene):
    """Cena que redesenha o plano e a faixa inteiros em cada animação.

    Sem isso o Manim congela num fundo estático tudo que não está sendo animado e
    que veio antes na lista da cena, e a faixa e os pontos param de atualizar.

    A animação é cortada em trechos: cada vez que um balão aparece, o trecho termina,
    para a apresentação só avançar quando quem fala quiser. As pausas que viriam logo
    depois do corte são ignoradas, e o trecho seguinte começa direto no movimento.
    """

    cortado = False

    def play(self, *animacoes, **opcoes):
        self.cortado = False
        super().play(*animacoes, **opcoes)
        if any(hasattr(m, "e_balao") for a in animacoes if isinstance(a, FadeIn)
               for m in a.mobject.get_family()):
            super().wait(PAUSA_ANTES_DO_CORTE)
            self.next_section()
            self.cortado = True

    def wait(self, *args, **opcoes):
        if not self.cortado:
            super().wait(*args, **opcoes)

    def tocar(self, *animacoes, **opcoes):
        vivos = [UpdateFromFunc(m, lambda m: m) for m in self.redesenhar()]
        self.play(*animacoes, *vivos, **opcoes)

    def redesenhar(self):
        return []
