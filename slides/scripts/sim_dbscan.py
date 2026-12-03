"""Lógica do ``DBSCANClassico`` e do ``DBSCANClusteringS``, sem desenho."""
from dataclasses import dataclass

from sim_kmeans import dist2

RUIDO = -2
NAO_VISITADO = -1


def dentro(pontos, i, j, eps):
    return dist2(pontos[i], pontos[j]) <= eps * eps


def vizinhos(pontos, i, eps):
    return [j for j in range(len(pontos)) if dentro(pontos, i, j, eps)]


# ---------------------------------------------------------------- clássico
def classico(pontos, eps, min_pts):
    """Devolve ``(rotulos, eventos)``.

    Eventos: ("consulta", i, vizinhos), ("ruido", i), ("cluster", i, id),
    ("fila", i), ("rotula", q, id), ("resgata", q, id).
    """
    n = len(pontos)
    rotulos = [NAO_VISITADO] * n
    eventos = []
    cluster = 0
    for i in range(n):
        if rotulos[i] != NAO_VISITADO:
            continue
        viz = vizinhos(pontos, i, eps)
        eventos.append(("consulta", i, viz))
        if len(viz) < min_pts:
            rotulos[i] = RUIDO
            eventos.append(("ruido", i))
            continue
        rotulos[i] = cluster
        eventos.append(("cluster", i, cluster))
        fila = list(viz)
        na_fila = set(fila)
        for q in fila:
            eventos.append(("fila", q))
        posicao = 0
        while posicao < len(fila):
            q = fila[posicao]
            if rotulos[q] == RUIDO:
                rotulos[q] = cluster
                eventos.append(("resgata", q, cluster))
            if rotulos[q] == NAO_VISITADO:
                rotulos[q] = cluster
                eventos.append(("rotula", q, cluster))
                viz_q = vizinhos(pontos, q, eps)
                eventos.append(("consulta", q, viz_q))
                if len(viz_q) >= min_pts:
                    for v in viz_q:
                        if v not in na_fila:
                            fila.append(v)
                            na_fila.add(v)
                            eventos.append(("fila", v))
            posicao += 1
        cluster += 1
    return rotulos, eventos


# ---------------------------------------------------------------- paralelo
def faixas(n, threads):
    """Faixas ``[inicio, fim)`` do DBSCANClusteringS (fórmula diferente da do k-means)."""
    threads = max(1, min(threads, n))
    return [(t * n // threads, (t + 1) * n // threads) for t in range(threads)]


@dataclass
class BuscaNucleo:
    ponto: int
    examinados: int  # quantos j foram testados antes de parar
    vizinhos: list  # vizinhos achados (para em min_pts)
    nucleo: bool


def _raiz_local(pai, x):
    while pai[x] != x:
        pai[x] = pai[pai[x]]
        x = pai[x]
    return x


def _raiz(pai, x):
    while pai[x] != x:
        x = pai[x]
    return x


@dataclass
class PassoMerge:
    thread: int
    aresta: tuple
    tipo: str  # "raizes" | "cas_ok" | "cas_falhou" | "ja_unidos"
    menor: int = -1
    maior: int = -1


def uniao_concorrente(pai, thread, i, j):
    """``unionConcurrent`` como gerador: cada ``yield`` é um ponto de intercalação."""
    while True:
        ra, rb = _raiz(pai, i), _raiz(pai, j)
        if ra == rb:
            yield PassoMerge(thread, (i, j), "ja_unidos", ra, rb)
            return
        menor, maior = min(ra, rb), max(ra, rb)
        yield PassoMerge(thread, (i, j), "raizes", menor, maior)
        if pai[menor] == menor:  # compareAndSet(menor, menor, maior)
            pai[menor] = maior
            yield PassoMerge(thread, (i, j), "cas_ok", menor, maior)
            return
        yield PassoMerge(thread, (i, j), "cas_falhou", menor, maior)


def merge(pai_local, arestas):
    """Fase 3 com intercalação em rodízio: cada thread avança um passo por rodada."""
    pai = list(pai_local)

    def tarefa(t):
        for i, j in arestas[t]:
            yield from uniao_concorrente(pai, t, i, j)

    ativas = [tarefa(t) for t in range(len(arestas))]
    passos = []
    while ativas:
        for g in list(ativas):
            passo = next(g, None)
            if passo is None:
                ativas.remove(g)
            else:
                passos.append(passo)
    return pai, passos


def _raizes(pai, aresta):
    return sorted((_raiz(pai, aresta[0]), _raiz(pai, aresta[1])))


@dataclass
class Disputa:
    a: int  # thread cujo CAS falha
    feitas_a: int  # arestas que ela já processou
    b: int  # thread que chega primeiro ao CAS
    feitas_b: int


def achar_disputa(pai_local, arestas):
    """Procura um estado alcançável da fase 3 em que um CAS pode falhar.

    No estado inicial a raiz ``menor`` de cada thread fica na própria faixa, então
    não há disputa. Ela só aparece depois que uma thread liga a sua raiz à de outra
    faixa e passa a escrever lá.
    """
    for a in range(len(arestas)):
        for b in range(len(arestas)):
            if a == b:
                continue
            pai = list(pai_local)
            for feitas_a, ea in enumerate(arestas[a]):
                menor, maior = _raizes(pai, ea)
                if menor != maior:
                    # As arestas de b já unidas são consumidas sem escrever nada.
                    for feitas_b, eb in enumerate(arestas[b]):
                        rb = _raizes(pai, eb)
                        if rb[0] != rb[1]:
                            if rb[0] == menor:
                                return Disputa(a, feitas_a, b, feitas_b)
                            break
                for _ in uniao_concorrente(pai, a, *ea):
                    pass
    return None


def encenar_disputa(pai_local, arestas, disputa):
    """Intercalação válida: as duas leem as raízes; b faz o CAS; o CAS de a falha.

    Devolve ``(pai, passos, inicio)``, onde ``inicio`` é o índice do primeiro passo
    da disputa dentro de ``passos``.
    """
    a, b = disputa.a, disputa.b
    pai = list(pai_local)
    passos = []
    for t, feitas in ((a, disputa.feitas_a), (b, disputa.feitas_b)):
        for i, j in arestas[t][:feitas]:
            passos.extend(uniao_concorrente(pai, t, i, j))
    inicio = len(passos)
    primeira = uniao_concorrente(pai, a, *arestas[a][disputa.feitas_a])
    segunda = uniao_concorrente(pai, b, *arestas[b][disputa.feitas_b])
    passos += [next(primeira), next(segunda), next(segunda)]
    passos.extend(primeira)
    return pai, passos, inicio


@dataclass
class Execucao:
    faixas: list
    buscas: list  # fase 1: uma lista de BuscaNucleo por thread
    nucleo: list
    passos_locais: list  # fase 2, por thread: (i, j, "local" | "pendente", pai após o passo)
    custos_fase2: list  # fase 2, por thread: cálculos de distância
    pai_local: list
    arestas: list  # pares pendentes por thread
    pai: list  # após a fase 3
    passos_merge: list
    rotulos_nucleo: list  # após a fase 4a
    buscas_borda: list  # fase 4b, por thread: (ponto, examinados, núcleo vizinho ou None)
    rotulos: list
    clusters: int


def paralelo(pontos, eps, min_pts, threads):
    n = len(pontos)
    partes = faixas(n, threads)

    # Fase 1: núcleos.
    nucleo = [False] * n
    buscas = []
    for inicio, fim in partes:
        da_thread = []
        for i in range(inicio, fim):
            achados, examinados = [], 0
            for j in range(n):
                examinados += 1
                if dentro(pontos, i, j, eps):
                    achados.append(j)
                    if len(achados) >= min_pts:
                        nucleo[i] = True
                        break
            da_thread.append(BuscaNucleo(i, examinados, achados, nucleo[i]))
        buscas.append(da_thread)

    # Fase 2: uniões locais e pares pendentes.
    pai_local = list(range(n))
    arestas, passos_locais, custos = [], [], []
    for inicio, fim in partes:
        pendentes, passos, custo = [], [], 0
        for i in range(inicio, fim):
            if not nucleo[i]:
                continue
            for j in range(i + 1, n):
                if not nucleo[j]:
                    continue
                custo += 1
                if not dentro(pontos, i, j, eps):
                    continue
                if j < fim:
                    ra, rb = _raiz_local(pai_local, i), _raiz_local(pai_local, j)
                    if ra != rb:
                        pai_local[min(ra, rb)] = max(ra, rb)
                    passos.append((i, j, "local", list(pai_local)))
                else:
                    pendentes.append((i, j))
                    passos.append((i, j, "pendente", None))
        arestas.append(pendentes)
        passos_locais.append(passos)
        custos.append(custo)

    # Fase 3: merge com CAS.
    pai, passos_merge = merge(pai_local, arestas)

    # Fase 4a: numeração sequencial dos clusters.
    rotulos = [RUIDO] * n
    ids = {}
    for i in range(n):
        if nucleo[i]:
            rotulos[i] = ids.setdefault(_raiz(pai, i), len(ids))
    rotulos_nucleo = list(rotulos)

    # Fase 4b: bordas e ruído.
    buscas_borda = []
    for inicio, fim in partes:
        da_thread = []
        for i in range(inicio, fim):
            if nucleo[i]:
                continue
            examinados, achado = 0, None
            for j in range(n):
                if not nucleo[j]:
                    continue
                examinados += 1
                if dentro(pontos, i, j, eps):
                    achado = j
                    rotulos[i] = rotulos[j]
                    break
            da_thread.append((i, examinados, achado))
        buscas_borda.append(da_thread)

    return Execucao(partes, buscas, nucleo, passos_locais, custos, pai_local, arestas,
                    pai, passos_merge, rotulos_nucleo, buscas_borda, rotulos, len(ids))
