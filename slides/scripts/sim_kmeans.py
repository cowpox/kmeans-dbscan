"""Lógica dos três k-means do projeto, sem desenho.

Segue ``KMeansClassico``, ``KMeansClustering`` e ``KMeansClusteringS``, inclusive a
ordem das somas em ponto flutuante.
"""
from dataclasses import dataclass

from java_random import JavaRandom


def dist2(a, b):
    soma = 0.0
    for x, y in zip(a, b):
        d = x - y
        soma += d * d
    return soma


def semeadura(pontos, k, seed):
    """k-means++. Devolve os índices dos pontos escolhidos como centros iniciais.

    No Java paralelo, a atualização de ``menor`` é feita por faixas (as mesmas da
    atribuição), com barreira; a soma e o sorteio seguem sequenciais, então os
    centros escolhidos são os mesmos para qualquer número de threads.
    """
    n = len(pontos)
    sorteio = JavaRandom(seed)
    escolhidos = [sorteio.next_int(n)]
    menor = [float("inf")] * n
    for _ in range(1, k):
        total = 0.0
        for i in range(n):
            menor[i] = min(menor[i], dist2(pontos[i], pontos[escolhidos[-1]]))
            total += menor[i]
        alvo = sorteio.next_double() * total
        escolhido = 0
        while escolhido < n - 1:
            alvo -= menor[escolhido]
            if alvo < 0:
                break
            escolhido += 1
        escolhidos.append(escolhido)
    return escolhidos


def faixas(n, threads):
    """Faixas de índices ``[inicio, fim)`` do k-means paralelo."""
    tamanho = (n + threads - 1) // threads
    quantas = (n + tamanho - 1) // tamanho
    return [(t * tamanho, min(n, t * tamanho + tamanho)) for t in range(quantas)]


def mais_proximo(ponto, centros):
    melhor, menor = 0, float("inf")
    for c, centro in enumerate(centros):
        d = dist2(ponto, centro)
        if d < menor:  # empate fica com o centro de menor índice
            melhor, menor = c, d
    return melhor


@dataclass
class Parcial:
    somas: list  # k x d
    contagens: list  # k


@dataclass
class Iteracao:
    numero: int
    centros_antes: list
    rotulos: list
    parciais: list  # uma Parcial por faixa
    total: Parcial
    centros: list
    deslocamento2: float
    convergiu: bool


@dataclass
class Execucao:
    sementes: list  # índices dos pontos escolhidos pelo k-means++
    faixas: list
    iteracoes: list
    fatias_reducao: list  # só na versão S: faixas sobre as k*d posições


def executar(pontos, k, seed, threads=1, tol=1e-4, max_iter=100, reducao_paralela=False):
    """``threads=1`` equivale ao clássico; ``reducao_paralela`` é a versão S."""
    n, d = len(pontos), len(pontos[0])
    sementes = semeadura(pontos, k, seed)
    centros = [list(pontos[i]) for i in sementes]
    partes = faixas(n, threads)

    celulas = k * d
    tamanho = (celulas + threads - 1) // threads
    fatias = [(r * tamanho, min(celulas, r * tamanho + tamanho))
              for r in range((celulas + tamanho - 1) // tamanho)]

    iteracoes = []
    for numero in range(1, max_iter + 1):
        rotulos = [0] * n
        parciais = []
        for inicio, fim in partes:
            parcial = Parcial([[0.0] * d for _ in range(k)], [0] * k)
            for i in range(inicio, fim):
                c = mais_proximo(pontos[i], centros)
                rotulos[i] = c
                parcial.contagens[c] += 1
                for j in range(d):
                    parcial.somas[c][j] += pontos[i][j]
            parciais.append(parcial)

        total = Parcial([[0.0] * d for _ in range(k)], [0] * k)
        for parcial in parciais:
            for c in range(k):
                total.contagens[c] += parcial.contagens[c]
                for j in range(d):
                    total.somas[c][j] += parcial.somas[c][j]

        novos = [
            [total.somas[c][j] / total.contagens[c] for j in range(d)]
            if total.contagens[c] else list(centros[c])
            for c in range(k)
        ]
        deslocamento2 = max(dist2(a, b) for a, b in zip(centros, novos))
        convergiu = tol >= 0 and deslocamento2 <= tol * tol
        iteracoes.append(Iteracao(numero, centros, rotulos, parciais, total, novos,
                                  deslocamento2, convergiu))
        centros = novos
        if convergiu:
            break

    return Execucao(sementes, partes, iteracoes, fatias if reducao_paralela else [])
