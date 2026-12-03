"""Comparação 1 × 2 × 4 threads, em passos simulados (não é tempo real).

Uma linha do tempo por número de threads, com uma pista por thread: verde quando a
thread trabalha, verde-escuro no trecho sequencial e cinza quando ela espera na
barreira. A largura total corresponde à execução com 1 thread.

Unidades: no k-means, um ponto atribuído; no DBSCAN, um cálculo de distância (fases 1,
2 e 4b), uma união (fase 3) ou um ponto numerado (fase 4a).
"""
from manim import FadeIn, UpdateFromAlphaFunc, VGroup, linear

import componentes as comp
import dataset
import sim_dbscan
import sim_kmeans
import tema
from cenas_kmeans import balao
from componentes import CenaBase, escrever, etapa, rotulo

PONTOS, PARAMETROS = dataset.carregar()
N = len(PONTOS)
THREADS = (1, 2, 4)
COR = {"trabalho": tema.VERDE, "sequencial": tema.VERDE_ESCURO, "espera": "#dfe6e2"}

X0, X1 = 230, 1460  # área das pistas
PISTA, VAO = 28, 6
Y_LINHAS = {1: 130, 2: 250, 4: 430}


def milhar(valor):
    return f"{valor:,}".replace(",", ".")


def vezes(valor):
    return f"{valor:.2f}".replace(".", ",") + "×"


def fases_kmeans(p):
    execucao = sim_kmeans.executar(PONTOS, PARAMETROS["k"], PARAMETROS["seed"], p)
    tamanhos = [fim - inicio for inicio, fim in execucao.faixas]
    tamanhos += [0] * (p - len(tamanhos))
    return [("paralela", tamanhos)] * len(execucao.iteracoes)


def fases_dbscan(p):
    e = sim_dbscan.paralelo(PONTOS, PARAMETROS["eps"], PARAMETROS["minPts"], p)
    return [
        ("paralela", [sum(b.examinados for b in t) for t in e.buscas]),
        ("paralela", list(e.custos_fase2)),
        ("paralela", [len(a) for a in e.arestas]),
        ("sequencial", [N] + [0] * (p - 1)),
        ("paralela", [sum(x[1] for x in t) for t in e.buscas_borda]),
    ]


def segmentos(fases, p):
    """(pista, início, duração, tipo) de cada trecho, e o total de passos."""
    trechos, relogio = [], 0
    for tipo, cargas in fases:
        duracao = max(cargas)
        if duracao == 0:
            continue
        for t in range(p):
            feito = cargas[t]
            if feito:
                trechos.append((t, relogio, feito, "sequencial" if tipo == "sequencial"
                                else "trabalho"))
            if feito < duracao:
                trechos.append((t, relogio + feito, duracao - feito, "espera"))
        relogio += duracao
    return trechos, relogio


class CenaComparacao(CenaBase):
    numero = 7
    fases = staticmethod(fases_kmeans)
    unidade = ""
    destaque = None  # (threads, pista, fase) do trecho de espera que recebe o balão

    def construct(self):
        dados = {p: segmentos(self.fases(p), p) for p in THREADS}
        total_1 = dados[1][1]
        escala = (X1 - X0) / total_1
        self.add(etapa(self.numero, "Comparação 1 × 2 × 4 threads"))
        estaticos, barras, totais = VGroup(), [], {}
        for p in THREADS:
            y = Y_LINHAS[p]
            estaticos.add(rotulo(f"{p} thread" + ("s" if p > 1 else ""), 24,
                                 y + p * (PISTA + VAO) / 2 - VAO / 2, tema.TINTA, 24))
            for t in range(p):
                yt = y + t * (PISTA + VAO)
                estaticos.add(escrever(f"T{t + 1}", X0 - 14, yt + PISTA / 2, 20, tema.CINZA,
                                       alinhar="direita"),
                              comp.retangulo(X0, yt, X1 - X0, PISTA, tema.VERDE_FUNDO, raio=4))
            for t, inicio, duracao, tipo in dados[p][0]:
                barras.append((p, t, inicio, duracao, tipo))
            texto = f"{milhar(dados[p][1])} passos"
            if p > 1:
                texto += f"  ({vezes(total_1 / dados[p][1])})"
            totais[p] = escrever(texto, X0 + dados[p][1] * escala + 14,
                                 y + p * (PISTA + VAO) / 2 - VAO / 2, 22, tema.TINTA, "BOLD")
        self.play(FadeIn(estaticos), run_time=0.6)

        formas = VGroup(*[comp.retangulo(X0 + inicio * escala, Y_LINHAS[p] + t * (PISTA + VAO),
                                         0.01, PISTA, COR[tipo], raio=3)
                          for p, t, inicio, duracao, tipo in barras])
        mostrados = set()
        self.add(formas)

        def atualizar(_, alpha):
            relogio = alpha * total_1
            for forma, (p, t, inicio, duracao, tipo) in zip(formas, barras):
                largura = max(0.01, min(duracao, relogio - inicio) * escala)
                if relogio > inicio:
                    forma.become(comp.retangulo(X0 + inicio * escala,
                                                Y_LINHAS[p] + t * (PISTA + VAO),
                                                largura, PISTA, COR[tipo], raio=3))
            for p in THREADS:
                if p not in mostrados and relogio >= dados[p][1]:
                    mostrados.add(p)
                    self.add(totais[p])

        self.play(UpdateFromAlphaFunc(formas, atualizar), run_time=12, rate_func=linear)
        for p in THREADS:
            if p not in mostrados:
                self.add(totais[p])
        self.wait(0.5)
        self.play(FadeIn(balao(f"passos simulados ({self.unidade}): não é tempo real",
                               ((X0 + X1) / 2, Y_LINHAS[4] + 4 * (PISTA + VAO)), 0, 130,
                               folga=6)), run_time=0.5)
        if self.destaque:
            p, t, fase = self.destaque
            esperas = [b for b in barras if b[0] == p and b[1] == t and b[4] == "espera"]
            _, _, inicio, duracao, _ = esperas[fase]
            alvo = (X0 + (inicio + duracao / 2) * escala, Y_LINHAS[p] + t * (PISTA + VAO) + PISTA)
            self.play(FadeIn(balao(f"T{t + 1} esperando a barreira", alvo, 120, 62,
                                   folga=4)), run_time=0.5)
        self.wait(1.5)


class KP08Comparacao(CenaComparacao):
    numero = 7
    fases = staticmethod(fases_kmeans)
    unidade = "pontos atribuídos"
    destaque = None


class DP08Comparacao(CenaComparacao):
    numero = 7
    fases = staticmethod(fases_dbscan)
    unidade = "distâncias e uniões"
    destaque = (2, 1, 0)


CENAS = [
    ("KP", 8, "comparacao_threads", KP08Comparacao),
    ("DP", 8, "comparacao_threads", DP08Comparacao),
]
