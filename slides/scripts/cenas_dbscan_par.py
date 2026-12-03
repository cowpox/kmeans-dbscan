"""Bloco DP: DBSCAN paralelo (DBSCANClusteringS) com 2 threads.

Mesmo layout dos outros blocos. Codificação no plano:
- núcleo: ponto escuro; não núcleo: cinza (até a fase 4);
- união local (fase 2): linha fina cinza entre dois núcleos da mesma faixa;
- par pendente (entre faixas): linha tracejada âmbar; vira sólida se o CAS une
  dois grupos na fase 3, e some se os dois já estavam unidos.
A disputa de CAS (cena 5) usa 4 threads e é um cenário possível, não o único.
"""
from manim import (
    Arrow, Create, DashedLine, FadeIn, FadeOut, Line, UpdateFromAlphaFunc,
    UpdateFromFunc, VGroup, linear,
)

import componentes as comp
import sim_dbscan
import tema
from cenas_dbscan import (
    EPS, MIN_PTS, N, PAR, PONTOS, ROTULOS, RUI, RUIDO, CenaDBSCAN, circulo_eps, xis,
)
from cenas_kmeans import balao
from cenas_kmeans_par import baloes_divisao, colorir_divisao, descolorir_divisao
from tema import px

THREADS = 2
PARTES = PAR.faixas
NOMES = [f"T{t + 1}" for t in range(THREADS)]
NUCLEO = PAR.nucleo
COR_NUCLEO = tema.TINTA
COR_LOCAL = "#7d8c84"
PASSOS_P = ["Divisão em faixas", "Fase 1: núcleos", "Fase 2: uniões locais",
            "Fase 3: merge com CAS", "Fase 4a: numerar clusters", "Fase 4b: bordas e ruído"]


def fase2(partes, threads_nucleo=NUCLEO):
    """Passos da fase 2 por thread, com a comparação em que cada um acontece.

    Devolve ``(passos, inicios, custos)``: ``passos[t]`` = [(custo, i, j, tipo)],
    ``inicios[t]`` = [(custo, i)] quando a thread começa o núcleo ``i``.
    """
    passos, inicios, custos = [], [], []
    for inicio, fim in partes:
        custo, da_thread, comecos = 0, [], []
        for i in range(inicio, fim):
            if not threads_nucleo[i]:
                continue
            comecos.append((custo, i))
            for j in range(i + 1, N):
                if not threads_nucleo[j]:
                    continue
                custo += 1
                if sim_dbscan.dentro(PONTOS, i, j, EPS):
                    da_thread.append((custo, i, j, "local" if j < fim else "pendente"))
        passos.append(da_thread)
        inicios.append(comecos)
        custos.append(custo)
    return passos, inicios, custos


PASSOS2, INICIOS2, CUSTOS2 = fase2(PARTES)
assert CUSTOS2 == PAR.custos_fase2
PENDENTES = [p for t in PASSOS2 for p in t if p[3] == "pendente"]
assert [(i, j) for _, i, j, _ in PENDENTES] == [e for a in PAR.arestas for e in a]
RESULTADO_MERGE = {}
for passo in PAR.passos_merge:
    if passo.tipo in ("cas_ok", "ja_unidos"):
        RESULTADO_MERGE[passo.aresta] = passo.tipo


def milhar(valor):
    return f"{valor:,}".replace(",", ".")


# ---------------------------------------------------------------- peças
def linha_local(cena, i, j):
    return Line(cena.pos(PONTOS[i]), cena.pos(PONTOS[j]), color=COR_LOCAL, stroke_width=2.5,
                stroke_opacity=0.9).set_z_index(comp.Z_LINHA)


def linha_pendente(cena, i, j):
    return DashedLine(cena.pos(PONTOS[i]), cena.pos(PONTOS[j]), color=tema.AMBAR,
                      stroke_width=3.5, dash_length=px(7)).set_z_index(comp.Z_LINHA)


def linha_unida(cena, i, j):
    return Line(cena.pos(PONTOS[i]), cena.pos(PONTOS[j]), color=tema.AMBAR_TXT,
                stroke_width=6).set_z_index(comp.Z_LINHA)


class CenaDP(CenaDBSCAN):
    passos = PASSOS_P
    partes = PARTES
    nomes_faixa = NOMES
    nomes_a_direita = False

    def cenario(self, fase=0, passo=None, pontos=True):
        """Estado no início da ``fase`` (0: nada; 2: núcleos; 3: linhas; 4: após o merge;
        5: após 4a; 6: final)."""
        super().cenario(passo=passo, pontos=pontos)
        self.locais, self.pendentes = VGroup(), VGroup()
        if fase >= 2:
            for i in range(N):
                self.marcar_nucleo(i)
        if fase in (3, 4):
            self.locais = VGroup(*[linha_local(self, i, j)
                                   for t in PASSOS2 for _, i, j, tipo in t if tipo == "local"])
            if fase == 3:
                self.pendentes = VGroup(*[linha_pendente(self, i, j) for _, i, j, _ in PENDENTES])
            else:
                self.pendentes = VGroup(*[linha_unida(self, i, j) for _, i, j, _ in PENDENTES
                                          if RESULTADO_MERGE[(i, j)] == "cas_ok"])
            self.add(self.locais, self.pendentes)
        if fase >= 5:
            for i in range(N):
                if NUCLEO[i]:
                    self.pintar_ponto(i, PAR.rotulos_nucleo[i])
        if fase >= 6:
            for i in range(N):
                self.pintar_ponto(i, ROTULOS[i])

    def marcar_nucleo(self, i):
        if NUCLEO[i]:
            self.plano.pontos[i].set_fill(COR_NUCLEO, opacity=1)
            self.faixa.celulas[i].set_fill(COR_NUCLEO, opacity=1)

    def px_faixa_meio(self, t):
        inicio, fim = self.partes[t]
        return comp.FAIXA_X + (inicio + fim) / 2 * comp.FAIXA_L / N, comp.FAIXA_Y

    def em_paralelo(self, progresso, totais, ao_avancar, run_time, aneis, cursores,
                    posicao, extras=()):
        """Cada thread avança no seu ritmo: ``progresso(t, alpha)`` dá até onde ela foi.

        ``ao_avancar(t, k)`` é chamado para cada passo ``k`` da thread; ``posicao(t, k)``
        dá o índice do ponto em que ela está.
        """
        feitos = [0] * len(totais)

        def atualizar(_, alpha):
            for t in range(len(totais)):
                alvo = progresso(t, alpha)
                while feitos[t] < alvo:
                    ao_avancar(t, feitos[t])
                    feitos[t] += 1
                i = posicao(t, max(0, min(feitos[t], totais[t]) - 1) if feitos[t] else 0)
                if i is not None:
                    aneis[t].move_to(self.pos(PONTOS[i]))
                    self.faixa.mover_cursor(cursores[t], i)

        return [UpdateFromAlphaFunc(aneis, atualizar, run_time=run_time, rate_func=linear)] + \
            [UpdateFromFunc(m, lambda m: m, run_time=run_time) for m in (cursores, *extras)]

    def cursores(self, inicios):
        aneis = VGroup(*[self.plano.anel(i) for i in inicios])
        cursores = VGroup(*[self.faixa.cursor(i) for i in inicios])
        return aneis, cursores


# ---------------------------------------------------------------- cenas
COR_THREAD = [tema.VERDE, tema.ROXO]


def balao_vizinhos(cena):
    return balao("cada thread busca vizinhos no dataset inteiro",
                 cena.plano.pixels([38.0, 28.0]), 140, -190)


class DP01Faixas(CenaDP):
    def construct(self):
        self.cenario(pontos=False)
        self.play(FadeIn(self.plano.pontos), run_time=1.0)
        self.add(self.xs, self.fila)
        self.tocar(*self.trocar_passo(0), run_time=0.6)
        for t, b in enumerate(baloes_divisao(self)):
            inicio, fim = PARTES[t]
            self.tocar(*[self.plano.pontos[i].animate.set_fill(COR_THREAD[t])
                         for i in range(inicio, fim)],
                       self.faixa.fundo[t].animate.set_fill(COR_THREAD[t], opacity=0.55),
                       FadeIn(b), run_time=1.0)
            self.wait(0.8)
        self.tocar(FadeIn(balao_vizinhos(self)), run_time=0.6)


def balao_nucleo(cena):
    i = next(i for i in range(PARTES[1][0], N) if NUCLEO[i])
    return balao("núcleo: para ao achar 4 vizinhos", cena.px(i), 0, -130, folga=18)


class DP02Fase1(CenaDP):
    def construct(self):
        self.cenario(passo=0)
        colorir_divisao(self)
        baloes, vizinhos = baloes_divisao(self), balao_vizinhos(self)
        self.add(baloes, vizinhos)
        self.tocar(*self.trocar_passo(1), *descolorir_divisao(self), FadeOut(baloes),
                   FadeOut(vizinhos), run_time=0.8)
        aneis, cursores = self.cursores([inicio for inicio, _ in PARTES])
        circulos = VGroup(*[circulo_eps(self.pos(PONTOS[inicio])) for inicio, _ in PARTES])
        self.tocar(FadeIn(aneis), FadeIn(cursores), FadeIn(circulos), run_time=0.6)
        tamanhos = [fim - inicio for inicio, fim in PARTES]

        def avancar(t, k):
            self.marcar_nucleo(PARTES[t][0] + k)

        def posicao(t, k):
            i = PARTES[t][0] + k
            circulos[t].move_to(self.pos(PONTOS[i]))
            return i

        self.tocar(*self.em_paralelo(lambda t, a: int(a * tamanhos[t] + 1e-9), tamanhos,
                                     avancar, 10, aneis, cursores, posicao, [circulos]))
        self.tocar(FadeOut(aneis), FadeOut(cursores), FadeOut(circulos), run_time=0.5)
        self.tocar(FadeIn(balao_nucleo(self)), run_time=0.5)
        self.wait(1.2)


def balao_pendente(cena):
    _, i, j, _ = next(p for p in PENDENTES if 60 < PONTOS[p[1]][0] < 95)
    a, b = cena.px(i), cena.px(j)
    return balao("par entre faixas: fica pendente", ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),
                 0, -150, folga=6)


def balao_desbalanco(cena):
    return balao(f"T1: {milhar(CUSTOS2[0])} comparações; T2: {milhar(CUSTOS2[1])}",
                 cena.px_faixa_meio(1), -300, -100, folga=10)


class DP03Fase2(CenaDP):
    def construct(self):
        self.cenario(fase=2, passo=1)
        anterior = balao_nucleo(self)
        self.add(anterior)
        self.tocar(*self.trocar_passo(2), FadeOut(anterior), run_time=0.6)
        aneis, cursores = self.cursores([INICIOS2[t][0][1] for t in range(THREADS)])
        self.tocar(FadeIn(aneis), FadeIn(cursores), run_time=0.5)

        linhas = [[linha_local(self, i, j) if tipo == "local" else linha_pendente(self, i, j)
                   for _, i, j, tipo in PASSOS2[t]] for t in range(THREADS)]
        for t in range(THREADS):
            for m in linhas[t]:
                m.set_stroke(opacity=0)
        todas = VGroup(*[m for t in linhas for m in t])
        self.add(todas)
        maior = max(CUSTOS2)
        totais = [len(PASSOS2[t]) for t in range(THREADS)]
        custo_atual = [0.0]

        def progresso(t, alpha):
            custo_atual[0] = alpha * maior
            return sum(1 for c, *_ in PASSOS2[t] if c <= custo_atual[0])

        def avancar(t, k):
            m = linhas[t][k]
            m.set_stroke(opacity=0.9)

        def posicao(t, _):
            atual = [i for c, i in INICIOS2[t] if c <= custo_atual[0]]
            return atual[-1] if atual else INICIOS2[t][0][1]

        self.tocar(*self.em_paralelo(progresso, totais, avancar, 14, aneis, cursores, posicao,
                                     [todas]))
        self.tocar(FadeOut(aneis), FadeOut(cursores), run_time=0.4)
        self.remove(todas)
        self.cenario_linhas()
        pendente = balao_pendente(self)
        self.tocar(FadeIn(pendente), run_time=0.5)
        self.wait(1.2)
        self.tocar(FadeOut(pendente), FadeIn(balao_desbalanco(self)), run_time=0.5)
        self.wait(1.4)

    def cenario_linhas(self):
        self.locais = VGroup(*[linha_local(self, i, j)
                               for t in PASSOS2 for _, i, j, tipo in t if tipo == "local"])
        self.pendentes = VGroup(*[linha_pendente(self, i, j) for _, i, j, _ in PENDENTES])
        self.add(self.locais, self.pendentes)


def balao_so_t1(cena):
    return balao("só T1 tem pares pendentes: T2 fica parada", cena.px_faixa_meio(1),
                 -200, -100, folga=10)


def balao_merge(cena):
    unidas = sum(1 for v in RESULTADO_MERGE.values() if v == "cas_ok")
    _, i, j, _ = next(p for p in PENDENTES if RESULTADO_MERGE[(p[1], p[2])] == "cas_ok")
    a, b = cena.px(i), cena.px(j)
    return balao(f"{unidas} pares unem grupos com CAS; os outros já estavam unidos",
                 ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), 60, -170, folga=6)


class DP04Fase3(CenaDP):
    def construct(self):
        self.cenario(fase=3, passo=2)
        anterior = balao_desbalanco(self)
        self.add(anterior)
        so_t1 = balao_so_t1(self)
        self.tocar(*self.trocar_passo(3), FadeOut(anterior), FadeIn(so_t1), run_time=0.6)
        self.wait(1.2)
        self.tocar(FadeOut(so_t1), run_time=0.4)
        aneis, cursores = self.cursores([PENDENTES[0][1]])
        self.tocar(FadeIn(aneis), FadeIn(cursores), run_time=0.4)
        unidas = VGroup()
        novas = {}
        for k, (_, i, j, _) in enumerate(PENDENTES):
            if RESULTADO_MERGE[(i, j)] == "cas_ok":
                novas[k] = linha_unida(self, i, j).set_stroke(opacity=0)
                unidas.add(novas[k])
        self.add(unidas)

        def avancar(_, k):
            self.pendentes[k].set_stroke(opacity=0)
            if k in novas:
                novas[k].set_stroke(opacity=1)

        self.tocar(*self.em_paralelo(lambda t, a: int(a * len(PENDENTES) + 1e-9),
                                     [len(PENDENTES)], avancar, 9, aneis, cursores,
                                     lambda t, k: PENDENTES[k][1], [self.pendentes, unidas]))
        self.tocar(FadeOut(aneis), FadeOut(cursores), run_time=0.4)
        self.tocar(FadeIn(balao_merge(self)), run_time=0.5)
        self.wait(1.4)


# ---------------------------------------------------------------- disputa (4 threads)
QUATRO = sim_dbscan.paralelo(PONTOS, EPS, MIN_PTS, 4)
DISPUTA = sim_dbscan.achar_disputa(QUATRO.pai_local, QUATRO.arestas)
_, PASSOS_DISPUTA, INICIO_DISPUTA = sim_dbscan.encenar_disputa(
    QUATRO.pai_local, QUATRO.arestas, DISPUTA)
CENA_DISPUTA = PASSOS_DISPUTA[INICIO_DISPUTA:]
COR4 = [tema.VERDE, tema.ROXO, tema.CLUSTERS[1], tema.VERDE_ESCURO]


class DP05DisputaCAS(CenaDP):
    partes = QUATRO.faixas
    nomes_faixa = [f"T{t + 1}" for t in range(4)]

    def construct(self):
        self.cenario(fase=4, passo=3)
        self.remove(self.locais, self.pendentes)
        self.add(self.locais.set_stroke(opacity=0.25), self.pendentes.set_stroke(opacity=0.25))
        a, b = DISPUTA.a, DISPUTA.b
        ea = QUATRO.arestas[a][DISPUTA.feitas_a]
        eb = QUATRO.arestas[b][DISPUTA.feitas_b]
        selo = balao("com 4 threads: um cenário possível", self.px_faixa_meio(2), -120, -100,
                     folga=10)
        self.tocar(FadeIn(selo), run_time=0.6)
        self.wait(1.2)
        self.tocar(FadeOut(selo), run_time=0.4)

        arestas = VGroup(
            DashedLine(self.pos(PONTOS[ea[0]]), self.pos(PONTOS[ea[1]]), color=COR4[a],
                       stroke_width=6, dash_length=px(9)),
            DashedLine(self.pos(PONTOS[eb[0]]), self.pos(PONTOS[eb[1]]), color=COR4[b],
                       stroke_width=6, dash_length=px(9)),
        ).set_z_index(comp.Z_LINHA + 0.5)
        self.tocar(Create(arestas), run_time=0.8)
        nomes = {a: f"T{a + 1}", b: f"T{b + 1}"}
        textos = {
            "raizes": "{t} lê as raízes: {menor} e {maior}",
            "cas_ok": "{t}: CAS ok, {menor} passa a apontar para {maior}",
            "cas_falhou": "{t}: CAS falha, a raiz {menor} já mudou",
        }
        aneis = VGroup()
        balao_atual = VGroup()
        setas = VGroup()
        for n, p in enumerate(CENA_DISPUTA):
            texto = textos[p.tipo].format(t=nomes[p.thread], menor=p.menor, maior=p.maior)
            alvo = self.px(p.menor)
            novo = balao(texto, alvo, 0 if n % 2 else 60, -150 if p.thread == a else 140,
                         folga=18)
            animacoes = [FadeOut(balao_atual), FadeIn(novo)]
            if p.tipo == "raizes":
                for r in (p.menor, p.maior):
                    anel = self.plano.anel(r, COR4[p.thread], raio=16 + 5 * (p.thread == b),
                                           espessura=5)
                    aneis.add(anel)
                    animacoes.append(Create(anel))
            elif p.tipo == "cas_ok":
                seta = Arrow(self.pos(PONTOS[p.menor]), self.pos(PONTOS[p.maior]), buff=px(14),
                             color=COR4[p.thread], stroke_width=7).set_z_index(comp.Z_BALAO)
                setas.add(seta)
                animacoes.append(Create(seta))
            else:
                falha = xis(self.pos(PONTOS[p.menor]), 16, "#c0392b").set_z_index(comp.Z_BALAO)
                setas.add(falha)
                animacoes.append(FadeIn(falha))
            self.tocar(*animacoes, run_time=0.8)
            balao_atual = novo
            self.wait(1.6)
        self.wait(0.6)


def balao_4a(cena):
    return balao("uma thread numera os clusters na ordem dos índices",
                 cena.px_faixa_meio(0), 200, -100, folga=10)


class DP06Fase4a(CenaDP):
    def construct(self):
        self.cenario(fase=4, passo=3)
        anterior = balao_merge(self)
        self.add(anterior)
        self.tocar(*self.trocar_passo(4), FadeOut(anterior), FadeOut(self.locais),
                   FadeOut(self.pendentes), run_time=0.8)
        explicacao = balao_4a(self)
        self.tocar(FadeIn(explicacao), run_time=0.5)
        self.wait(1.0)
        cursor = self.faixa.cursor(0)
        anel = self.plano.anel(0)
        self.tocar(FadeIn(cursor), FadeIn(anel), FadeOut(explicacao), run_time=0.4)
        feitos = [0]

        def atualizar(_, alpha):
            alvo = int(alpha * N + 1e-9)
            while feitos[0] < alvo:
                i = feitos[0]
                if NUCLEO[i]:
                    self.pintar_ponto(i, PAR.rotulos_nucleo[i])
                feitos[0] += 1
            atual = min(alvo, N - 1)
            anel.move_to(self.pos(PONTOS[atual]))
            self.faixa.mover_cursor(cursor, atual)

        self.tocar(UpdateFromAlphaFunc(anel, atualizar, run_time=8, rate_func=linear),
                   UpdateFromFunc(cursor, lambda m: m, run_time=8))
        self.tocar(FadeOut(cursor), FadeOut(anel), run_time=0.4)
        self.wait(0.6)


def balao_borda(cena):
    i = next(i for i in range(N) if not NUCLEO[i] and ROTULOS[i] != RUIDO)
    return balao("borda: cor do primeiro núcleo vizinho", cena.px(i), 0, -130, folga=18)


class DP07Fase4b(CenaDP):
    def construct(self):
        self.cenario(fase=5, passo=4)
        self.tocar(*self.trocar_passo(5), run_time=0.6)
        nao_nucleo = [[i for i in range(inicio, fim) if not NUCLEO[i]] for inicio, fim in PARTES]
        aneis, cursores = self.cursores([t[0] for t in nao_nucleo])
        self.tocar(FadeIn(aneis), FadeIn(cursores), run_time=0.4)

        def avancar(t, k):
            i = nao_nucleo[t][k]
            self.pintar_ponto(i, ROTULOS[i])

        totais = [len(t) for t in nao_nucleo]
        self.tocar(*self.em_paralelo(lambda t, a: int(a * totais[t] + 1e-9), totais, avancar,
                                     6, aneis, cursores, lambda t, k: nao_nucleo[t][k]))
        self.tocar(FadeOut(aneis), FadeOut(cursores), run_time=0.4)
        self.tocar(FadeIn(balao_borda(self)), run_time=0.5)
        self.wait(1.0)
        igual = balao(f"igual ao original: {max(ROTULOS) + 1} clusters e "
                      f"{ROTULOS.count(RUIDO)} pontos de ruído",
                      self.px(RUI), -150, 170, folga=16)
        self.tocar(FadeIn(igual), run_time=0.5)
        self.wait(1.4)


CENAS = [
    ("DP", 1, "faixas", DP01Faixas),
    ("DP", 2, "fase1_nucleos", DP02Fase1),
    ("DP", 3, "fase2_unioes_locais", DP03Fase2),
    ("DP", 4, "fase3_merge", DP04Fase3),
    ("DP", 5, "disputa_cas", DP05DisputaCAS),
    ("DP", 6, "fase4a_numerar", DP06Fase4a),
    ("DP", 7, "fase4b_bordas", DP07Fase4b),
]
