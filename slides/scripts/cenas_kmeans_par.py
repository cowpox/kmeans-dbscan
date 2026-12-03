"""Bloco KP: k-means paralelo (KMeansClustering e a variante S) com 2 threads.

Segue o layout do bloco KO: plano, faixa de índices dividida entre as threads, número
da etapa e balões com setas. Na linha de cada faixa ficam os acumuladores da thread
(quantos pontos ela já somou em cada cluster).
"""
import random

from manim import (
    Circle, Create, FadeIn, FadeOut, GrowFromCenter, Transform, UpdateFromAlphaFunc,
    UpdateFromFunc, VGroup, linear,
)

import componentes as comp
import sim_kmeans
import tema
from cenas_kmeans import (
    EXECUCAO, ITS, K, N, PARAMETROS, PONTOS, SEMENTES, CenaKMeans, balao, centros_apos,
)
from componentes import escrever, etapa, ligar, linha, rotulo
from tema import px

THREADS = 2
EXEC_P = sim_kmeans.executar(PONTOS, K, PARAMETROS["seed"], THREADS)
EXEC_S = sim_kmeans.executar(PONTOS, K, PARAMETROS["seed"], THREADS, reducao_paralela=True)
assert [it.rotulos for it in EXEC_P.iteracoes] == [it.rotulos for it in ITS]
assert [it.rotulos for it in EXEC_S.iteracoes] == [it.rotulos for it in ITS]
assert EXEC_P.sementes == EXECUCAO.sementes
PARTES = EXEC_P.faixas
NOMES = [f"T{t + 1}" for t in range(len(PARTES))]
PASSOS_P = ["Divisão em faixas", "Centros iniciais", "Atribuição paralela", "Barreira",
            "Junção e atualização", "Repetir até convergir"]
COR_THREAD = [tema.VERDE, tema.ROXO]
TEXTO_THREAD = [tema.VERDE_TXT, tema.ROXO]
RECUO = 52  # início dos acumuladores, depois do nome da thread


def thread_de(i):
    return next(t for t, (inicio, fim) in enumerate(PARTES) if inicio <= i < fim)


# ---------------------------------------------------------------- acumuladores
def contador(t, c, valor):
    """Bolinha da cor do cluster e a contagem da thread ``t``, na linha da faixa."""
    x = comp.FAIXA_X + PARTES[t][0] * comp.FAIXA_L / N + RECUO + 78 * c
    y = comp.FAIXA_Y - 18
    bolinha = Circle(radius=px(8)).set_fill(tema.CLUSTERS[c], opacity=1).set_stroke(width=0)
    bolinha.move_to(tema.ponto(x + 8, y))
    return VGroup(bolinha, escrever(str(valor), x + 22, y, 22, tema.TINTA, "BOLD"))


def contadores(valores):
    """``valores[t][c]``: um grupo por thread, um item por cluster."""
    return VGroup(*[VGroup(*[contador(t, c, valores[t][c]) for c in range(K)])
                    for t in range(THREADS)])


ZERADOS = [[0] * K for _ in range(THREADS)]


def finais(iteracao):
    return [list(p.contagens) for p in EXEC_P.iteracoes[iteracao - 1].parciais]


def px_faixa_meio(t):
    inicio, fim = PARTES[t]
    return comp.FAIXA_X + (inicio + fim) / 2 * comp.FAIXA_L / N, comp.FAIXA_Y


def px_contadores(t):
    return comp.FAIXA_X + PARTES[t][0] * comp.FAIXA_L / N + RECUO + 110, comp.FAIXA_Y - 30


# ---------------------------------------------------------------- cena base
class CenaKP(CenaKMeans):
    passos = PASSOS_P
    partes = PARTES
    nomes_faixa = NOMES
    nomes_a_direita = False

    def cenario(self, contagens=None, **opcoes):
        super().cenario(**opcoes)
        self.contas = contadores(contagens) if contagens else VGroup()
        self.add(self.contas)

    def cursores(self):
        """Um anel e um cursor por thread, no início da sua faixa."""
        aneis = VGroup(*[self.plano.anel(inicio) for inicio, _ in PARTES])
        cursores = VGroup(*[self.faixa.cursor(inicio) for inicio, _ in PARTES])
        return aneis, cursores

    def em_paralelo(self, aneis, cursores, ao_processar, extras=(), ligacoes=None,
                    rotulos=None, centros=None):
        """As threads percorrem as suas faixas ao mesmo tempo, no mesmo ritmo.

        ``ao_processar(t, i)`` é chamado uma vez por índice, na ordem de cada faixa.
        """
        feitos = [inicio for inicio, _ in PARTES]
        posicoes = [self.pos(q) for q in centros] if centros else None

        def atualizar(_, alpha):
            for t, (inicio, fim) in enumerate(PARTES):
                alvo = inicio + int(alpha * (fim - inicio) + 1e-9)
                while feitos[t] < alvo:
                    ao_processar(t, feitos[t])
                    feitos[t] += 1
                atual = min(alvo, fim - 1)
                aneis[t].move_to(self.pos(PONTOS[atual]))
                self.faixa.mover_cursor(cursores[t], atual)
                if ligacoes is not None:
                    r = rotulos[atual]
                    ligacoes[t].set_stroke(color=tema.CLUSTERS[r])
                    ligar(ligacoes[t], self.pos(PONTOS[atual]), posicoes[r])

        moveis = [cursores, *extras] + ([ligacoes] if ligacoes is not None else [])
        return [UpdateFromAlphaFunc(aneis, atualizar)] + \
            [UpdateFromFunc(m, lambda m: m) for m in moveis]

    def atribuir(self, iteracao, run_time):
        """Atribuição paralela da iteração, com os acumuladores de cada thread."""
        rotulos = ITS[iteracao - 1].rotulos
        centros = centros_apos(iteracao - 1)
        contagens = [list(v) for v in ZERADOS]
        aneis, cursores = self.cursores()
        ligacoes = VGroup(*[linha(self.pos(PONTOS[inicio]), self.pos(centros[rotulos[inicio]]),
                                  tema.CLUSTERS[rotulos[inicio]])
                            for inicio, _ in PARTES])
        novos = contadores(contagens)
        self.tocar(FadeIn(aneis), FadeIn(cursores), FadeIn(ligacoes),
                   Transform(self.contas, novos), run_time=0.5)

        def processar(t, i):
            r = rotulos[i]
            self.plano.pontos[i].set_fill(tema.CLUSTERS[r])
            self.faixa.celulas[i].set_fill(tema.CLUSTERS[r], opacity=1)
            contagens[t][r] += 1
            self.contas[t][r].become(contador(t, r, contagens[t][r]))

        self.tocar(*self.em_paralelo(aneis, cursores, processar, [self.contas], ligacoes,
                                     rotulos, centros),
                   run_time=run_time, rate_func=linear)
        self.tocar(FadeOut(aneis), FadeOut(cursores), FadeOut(ligacoes), run_time=0.4)


# ---------------------------------------------------------------- cenas
def balao_mistura(cena):
    return balao("cada thread tem pontos de todos os grupos",
                 cena.px([38.0, 28.0]), 120, -190)


TEXTOS_DIVISAO = ["T1: primeira metade dos índices", "T2: a outra metade"]


def baloes_divisao(cena):
    return VGroup(*[balao(texto, px_faixa_meio(t), 0, -95, folga=10)
                    for t, texto in enumerate(TEXTOS_DIVISAO)])


def colorir_divisao(cena):
    """Pontos e faixa com a cor de cada thread, como no fim da cena da divisão."""
    for t, (inicio, fim) in enumerate(cena.partes):
        for i in range(inicio, fim):
            cena.plano.pontos[i].set_fill(COR_THREAD[t])
        cena.faixa.fundo[t].set_fill(COR_THREAD[t], opacity=0.55)


def descolorir_divisao(cena):
    return [*[p.animate.set_fill(tema.SEM_ROTULO) for p in cena.plano.pontos],
            *[cena.faixa.fundo[t].animate.set_fill(tema.FAIXAS[t], opacity=1)
              for t in range(THREADS)]]


class KP01Faixas(CenaKP):
    def construct(self):
        self.cenario(pontos=False)
        self.play(FadeIn(self.plano.pontos), run_time=1.0)
        self.tocar(*self.trocar_passo(0), run_time=0.6)
        self.wait(0.4)
        for t, b in enumerate(baloes_divisao(self)):
            inicio, fim = PARTES[t]
            self.tocar(*[self.plano.pontos[i].animate.set_fill(COR_THREAD[t])
                         for i in range(inicio, fim)],
                       self.faixa.fundo[t].animate.set_fill(COR_THREAD[t], opacity=0.55),
                       FadeIn(b), run_time=1.0)
            self.wait(0.8)
        self.tocar(FadeIn(balao_mistura(self)), run_time=0.6)


class KP02CentrosIniciais(CenaKP):
    def construct(self):
        self.cenario(passo=0)
        colorir_divisao(self)
        baloes, mistura = baloes_divisao(self), balao_mistura(self)
        self.add(baloes, mistura)
        self.tocar(*self.trocar_passo(1), *descolorir_divisao(self), FadeOut(baloes),
                   FadeOut(mistura), run_time=0.8)
        self.wait(0.3)

        sorteados = random.Random(7).sample(range(N), 5) + [EXECUCAO.sementes[0]]
        anel = self.plano.anel(sorteados[0])
        self.tocar(FadeIn(anel), run_time=0.3)
        for i in sorteados[1:]:
            self.tocar(anel.animate.move_to(self.pos(PONTOS[i])), run_time=0.25)
        marcadores = self.marcar(SEMENTES)
        self.tocar(FadeOut(anel), GrowFromCenter(marcadores[0]), run_time=0.7)
        self.wait(0.4)

        for c in (1, 2):
            linhas = self.linhas_d2(SEMENTES[:c])
            aneis, cursores = self.cursores()
            juntas = balao("T1 e T2 calculam as distâncias ao mesmo tempo",
                           px_faixa_meio(1), -420, -110, folga=10) if c == 1 else VGroup()
            self.tocar(FadeIn(aneis), FadeIn(cursores), FadeIn(juntas), run_time=0.5)

            def mostrar(_, i):
                if linhas[i] is not None:
                    linhas[i].set_stroke(opacity=linhas[i].opacidade)

            presentes = VGroup(*[m for m in linhas if m is not None])
            self.add(presentes)
            self.tocar(*self.em_paralelo(aneis, cursores, mostrar, [presentes]),
                       run_time=3.0 if c == 1 else 2.0, rate_func=linear)
            self.tocar(FadeOut(aneis), FadeOut(cursores), FadeOut(juntas), run_time=0.4)

            escolhido = self.plano.anel(EXECUCAO.sementes[c], raio=16, espessura=6)
            sozinho = balao("soma e sorteio: uma thread só", self.px(SEMENTES[c]),
                            -60, -130) if c == 1 else VGroup()
            self.tocar(Create(escolhido), FadeIn(sozinho), run_time=0.6)
            self.wait(1.0 if c == 1 else 0.4)
            self.tocar(FadeOut(escolhido), FadeOut(presentes), FadeOut(sozinho),
                       GrowFromCenter(marcadores[c]), run_time=0.7)
            self.wait(0.3)
        self.tocar(FadeIn(balao_iguais(self)), run_time=0.5)
        self.wait(0.6)

    def linhas_d2(self, escolhidos):
        """Uma linha por índice (``None`` se o ponto é um centro), ainda invisível."""
        d2 = [min(sim_kmeans.dist2(p, q) for q in escolhidos) for p in PONTOS]
        perto = [min(range(len(escolhidos)), key=lambda c: sim_kmeans.dist2(p, escolhidos[c]))
                 for p in PONTOS]
        maior = max(d2)
        linhas = []
        for p, c, d in zip(PONTOS, perto, d2):
            if d == 0:
                linhas.append(None)
                continue
            m = linha(self.pos(p), self.pos(escolhidos[c]), tema.CLUSTERS[c],
                      1.5 + 3.5 * d / maior, 0.0)
            m.opacidade = 0.10 + 0.80 * d / maior
            linhas.append(m)
        return linhas


def balao_iguais(cena):
    return balao("mesmos centros do original", cena.px(SEMENTES[1]), -40, -120)


def balao_acumuladores(cena):
    return balao("cada thread conta e soma só os seus pontos", px_contadores(1),
                 -40, -120, folga=8)


class KP03Atribuicao(CenaKP):
    def construct(self):
        self.cenario(centros_t=0, passo=1)
        anterior = balao_iguais(self)
        self.add(anterior)
        self.contas = contadores(ZERADOS)
        acumuladores = balao_acumuladores(self)
        self.tocar(*self.trocar_passo(2), FadeOut(anterior), FadeIn(self.contas),
                   FadeIn(acumuladores), run_time=0.8)
        self.wait(1.4)
        self.tocar(FadeOut(acumuladores), run_time=0.4)
        self.atribuir(1, run_time=10)
        self.wait(0.4)


def nome_pronta(t):
    inicio, fim = PARTES[t]
    x = comp.FAIXA_X + (inicio + fim) / 2 * comp.FAIXA_L / N
    return rotulo(f"{NOMES[t]} pronta", x, comp.FAIXA_Y - 18, tema.VERDE_TXT, 22,
                  alinhar="centro")


def marcas_pronta():
    return VGroup(*[nome_pronta(t) for t in range(THREADS)])


def balao_barreira(cena):
    x, y = px_faixa_meio(1)  # a seta para acima do "T2 pronta"
    return balao("só segue quando T1 e T2 terminam", (x, y - 32), -200, -90, folga=4)


class KP04Barreira(CenaKP):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=0, passo=2, contagens=finais(1))
        self.tocar(*self.trocar_passo(3), run_time=0.6)
        self.wait(0.3)
        for marca in marcas_pronta():
            self.tocar(FadeIn(marca), run_time=0.6)
            self.wait(0.4)
        self.tocar(FadeIn(balao_barreira(self)), run_time=0.6)
        self.wait(1.0)


def pilulas_soma(cena, iteracao=1):
    """Ao lado de cada nova média: contagem de T1 + T2 = total."""
    parciais = EXEC_P.iteracoes[iteracao - 1].parciais
    grupo = VGroup()
    for c in range(K):
        partes = [p.contagens[c] for p in parciais]
        texto = " + ".join(str(v) for v in partes) + f" = {sum(partes)} pontos"
        x, y = cena.px(ITS[iteracao - 1].centros[c])
        grupo.add(comp.valor_pilula(texto, x, y + 44, tema.CLUSTERS[c]))
    return grupo


def balao_juncao(cena):
    x, y = cena.px(ITS[0].centros[0])
    return balao("junção: uma thread, T1 e depois T2", (x, y + 62), 40, 110, folga=6)


class KP05Juncao(CenaKP):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=0, passo=3, contagens=finais(1))
        prontas = marcas_pronta()
        anterior = balao_barreira(self)
        self.add(prontas, anterior)
        self.tocar(*self.trocar_passo(4), FadeOut(anterior), FadeOut(prontas), run_time=0.8)
        self.wait(0.3)

        linhas, alvos = self.linhas_media()
        pilulas = pilulas_soma(self)
        self.tocar(*[Create(m) for m in linhas], *[GrowFromCenter(a) for a in alvos],
                   run_time=1.4)
        copias = [self.contas[t][c].copy() for t in range(THREADS) for c in range(K)]
        self.tocar(*[Transform(m, pilulas[n % K]) for n, m in enumerate(copias)],
                   run_time=1.2)
        self.remove(*copias)
        self.add(pilulas)
        juncao = balao_juncao(self)
        self.tocar(FadeIn(juncao), run_time=0.5)
        self.wait(1.4)
        self.tocar(FadeOut(juncao), FadeOut(pilulas), run_time=0.5)
        self.tocar(*self.mover_centros(1), FadeOut(alvos), run_time=1.8)
        self.fixar_trilhas(1)
        self.tocar(FadeOut(linhas), run_time=0.6)
        self.wait(0.5)


# ---------------------------------------------------------------- versão S
CEL_L, CEL_A = 66, 46


def celulas_s():
    """As k·d somas como posições seguidas, no canto superior direito do plano."""
    x0 = comp.PLANO_X + comp.PLANO_L - 24 - K * 2 * CEL_L
    y0 = comp.PLANO_Y + 58
    grupo = VGroup()
    for c in range(K):
        for j, eixo in enumerate("xy"):
            x = x0 + (2 * c + j) * CEL_L
            fundo = comp.retangulo(x + 3, y0, CEL_L - 6, CEL_A, tema.CLUSTERS[c], raio=8)
            grupo.add(VGroup(fundo, escrever(eixo, x + CEL_L / 2, y0 + CEL_A / 2, 24,
                                             tema.BRANCO, "BOLD", alinhar="centro")))
    return grupo.set_z_index(comp.Z_BALAO), x0, y0


def chaves_s(x0, y0):
    """Uma chave por fatia da redução, com o nome da thread."""
    grupo = VGroup()
    for t, (inicio, fim) in enumerate(EXEC_S.fatias_reducao):
        a, b = x0 + inicio * CEL_L + 4, x0 + fim * CEL_L - 4
        grupo.add(comp.retangulo(a, y0 - 14, b - a, 6, COR_THREAD[t], raio=3),
                  escrever(NOMES[t], (a + b) / 2, y0 - 34, 22, TEXTO_THREAD[t], "BOLD",
                           alinhar="centro"))
    return grupo.set_z_index(comp.Z_BALAO)


class KP06VersaoS(CenaKP):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=1, passo=4, contagens=finais(1))
        celulas, x0, y0 = celulas_s()
        chaves = chaves_s(x0, y0)
        novo = etapa(5, "Junção em fatias (versão S)")
        self.tocar(Transform(self.etapa, novo), run_time=0.6)
        self.tocar(FadeIn(celulas), run_time=0.6)
        explicacao = balao("as somas x e y de cada cluster", (x0 + 3 * CEL_L, y0 + CEL_A),
                           -120, 110, folga=8)
        self.tocar(FadeIn(explicacao), run_time=0.5)
        self.wait(1.2)
        fatias = balao("versão S: cada thread junta uma fatia", (x0 + 3 * CEL_L, y0 + CEL_A),
                       -120, 110, folga=8)
        self.tocar(FadeIn(chaves), FadeOut(explicacao), FadeIn(fatias), run_time=0.6)
        self.tocar(*[c[0].animate(rate_func=lambda a: 1 - abs(2 * a - 1))
                     .set_fill(tema.TINTA) for c in celulas], run_time=1.2)
        self.wait(1.2)
        self.tocar(FadeOut(celulas), FadeOut(chaves), FadeOut(fatias),
                   Transform(self.etapa, etapa(5, PASSOS_P[4])), run_time=0.6)
        self.wait(0.3)


def balao_final(cena):
    return balao(f"convergiu na iteração {len(ITS)}: igual ao original",
                 cena.px(ITS[-1].centros[0]), -330, -90)


class KP07Convergencia(CenaKP):
    def construct(self):
        self.cenario(rotulos=ITS[0].rotulos, centros_t=1, passo=4, contagens=finais(1))
        self.tocar(*self.trocar_passo(5), run_time=0.6)
        self.wait(0.3)
        for t in range(2, len(ITS) + 1):
            self.atribuir(t, run_time=2.6 if t == 2 else 1.8)
            self.tocar(*self.mover_centros(t), run_time=0.9)
            self.fixar_trilhas(t)
            self.wait(0.2)
        self.tocar(FadeIn(balao_final(self)), run_time=0.6)
        self.wait(0.8)


CENAS = [
    ("KP", 1, "faixas", KP01Faixas),
    ("KP", 2, "centros_iniciais", KP02CentrosIniciais),
    ("KP", 3, "atribuicao_paralela", KP03Atribuicao),
    ("KP", 4, "barreira", KP04Barreira),
    ("KP", 5, "juncao", KP05Juncao),
    ("KP", 6, "versao_s", KP06VersaoS),
    ("KP", 7, "convergencia", KP07Convergencia),
]
