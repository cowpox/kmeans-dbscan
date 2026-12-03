"""Dataset fictício único dos slides: três grupos próximos e alguns pontos isolados.

``python dataset.py --gerar`` procura um dataset que atenda às condições didáticas
e grava ``dados/pontos.csv`` e ``dados/parametros.json``. Os outros scripts só leem
esses dois arquivos.
"""
import collections
import json
import math
import random
import sys
from pathlib import Path

import sim_dbscan
import sim_kmeans

DADOS = Path(__file__).resolve().parent.parent / "dados"
LARGURA, ALTURA = 150.0, 58.0  # domínio do plano (proporção da área da mídia)
K = 3
GRUPOS = [  # centro x, centro y, desvio x, desvio y, pontos
    (38.0, 21.0, 7.0, 5.6, 48),
    (75.0, 40.0, 7.4, 5.0, 46),
    (112.0, 21.0, 6.6, 6.2, 46),
]
ISOLADOS = 10  # total: 150 pontos


def carregar():
    linhas = (DADOS / "pontos.csv").read_text(encoding="utf-8").split()[1:]
    pontos = [[float(v) for v in linha.split(",")[1:]] for linha in linhas]
    parametros = json.loads((DADOS / "parametros.json").read_text(encoding="utf-8"))
    return pontos, parametros


def _sortear(seed):
    r = random.Random(seed)
    pontos, grupo = [], []
    for g, (cx, cy, sx, sy, quantos) in enumerate(GRUPOS):
        feitos = 0
        while feitos < quantos:
            dx, dy = r.gauss(0, 1), r.gauss(0, 1)
            if dx * dx + dy * dy > 4.4:  # sem caudas longas, que virariam ruído
                continue
            pontos.append([round(cx + dx * sx, 2), round(cy + dy * sy, 2)])
            grupo.append(g)
            feitos += 1
    feitos = 0
    while feitos < ISOLADOS:
        p = [round(r.uniform(4, LARGURA - 4), 2), round(r.uniform(4, ALTURA - 4), 2)]
        no_rotulo = p[0] < 36 and p[1] > 48  # canto do rótulo da etapa
        if not no_rotulo and all(math.dist(p, q) > 7.5 for q in pontos):
            pontos.append(p)
            grupo.append(-1)
            feitos += 1
    ordem = list(range(len(pontos)))
    r.shuffle(ordem)  # índices embaralhados, como nos CSVs do projeto
    return [pontos[i] for i in ordem], [grupo[i] for i in ordem]


def _antecipar_borda(pontos, grupo, eps, min_pts):
    """Põe um ponto de borda no índice 0.

    Com isso o clássico o marca como ruído antes de achar o núcleo vizinho e o
    resgata depois, situação rara numa ordem puramente aleatória.
    """
    par = sim_dbscan.paralelo(pontos, eps, min_pts, 1)
    for i in range(len(pontos)):
        if not par.nucleo[i] and par.rotulos[i] != sim_dbscan.RUIDO:
            pontos, grupo = list(pontos), list(grupo)
            pontos[0], pontos[i] = pontos[i], pontos[0]
            grupo[0], grupo[i] = grupo[i], grupo[0]
            return pontos, grupo
    return pontos, grupo


def _avaliar_dbscan(pontos, grupo, eps, min_pts):
    n = len(pontos)
    if any(not (1 <= x <= LARGURA - 1 and 1 <= y <= ALTURA - 1) for x, y in pontos):
        return "fora do plano"
    if any(x < 36 and y > 48 for x, y in pontos):
        return "no canto do rótulo"
    # Nenhum par praticamente em cima da fronteira do raio.
    if any(abs(math.dist(pontos[i], pontos[j]) - eps) < 0.001
           for i in range(n) for j in range(i + 1, n)):
        return "par na fronteira de eps"
    par = sim_dbscan.paralelo(pontos, eps, min_pts, 2)
    if par.clusters != 3:
        return "clusters != 3"
    ruido = par.rotulos.count(sim_dbscan.RUIDO)
    bordas = [i for i in range(n) if not par.nucleo[i] and par.rotulos[i] != sim_dbscan.RUIDO]
    if not (6 <= ruido <= 16 and 6 <= len(bordas) <= 32):
        return "ruído ou bordas"
    # Cada cluster corresponde a um grupo.
    for c in range(3):
        grupos = [grupo[i] for i in range(n) if par.rotulos[i] == c and par.nucleo[i]]
        if len(grupos) < 25 or any(g != grupos[0] or g < 0 for g in grupos):
            return "cluster não corresponde a um grupo"
    # Sem borda disputada entre dois clusters (clássico e paralelo poderiam divergir).
    for i in bordas:
        perto = {par.rotulos[j] for j in sim_dbscan.vizinhos(pontos, i, eps) if par.nucleo[j]}
        if len(perto) > 1:
            return "borda ambígua"
    rotulos_classico, eventos = sim_dbscan.classico(pontos, eps, min_pts)
    if rotulos_classico != par.rotulos:
        return "clássico != paralelo"
    resgates = sum(1 for e in eventos if e[0] == "resgata")
    if not 1 <= resgates <= 6:
        return "resgates"
    # Todo cluster atravessa as quatro faixas.
    quatro = sim_dbscan.paralelo(pontos, eps, min_pts, 4)
    for c in range(3):
        for inicio, fim in quatro.faixas:
            if sum(1 for i in range(inicio, fim) if quatro.nucleo[i] and quatro.rotulos[i] == c) < 3:
                return "cluster não atravessa as faixas"
    if sim_dbscan.achar_disputa(quatro.pai_local, quatro.arestas) is None:
        return "sem disputa de CAS"
    return {"ruido": ruido, "bordas": len(bordas), "resgates": resgates}


def _procurar_seed_kmeans(pontos, grupo):
    melhor = None
    for seed in range(1, 600):
        ex = sim_kmeans.executar(pontos, K, seed)
        iteracoes = len(ex.iteracoes)
        if not 5 <= iteracoes <= 7 or not ex.iteracoes[-1].convergiu:
            continue
        rotulos = ex.iteracoes[-1].rotulos
        donos = []
        for g in range(3):
            do_grupo = [rotulos[i] for i in range(len(pontos)) if grupo[i] == g]
            dono = max(set(do_grupo), key=do_grupo.count)
            if do_grupo.count(dono) < 0.92 * len(do_grupo):
                break
            donos.append(dono)
        if len(set(donos)) != 3:
            continue
        # Prefere a execução em que os centros mais andam (mais fácil de ver).
        caminho = sum(math.dist(a, b) for it in ex.iteracoes
                      for a, b in zip(it.centros_antes, it.centros))
        if melhor is None or caminho > melhor[0]:
            melhor = (caminho, seed, iteracoes)
    return melhor


def gerar():
    motivos = collections.Counter()
    for seed_dados in range(1, 20000):
        if seed_dados % 50 == 0:
            print(f"seed {seed_dados}: {dict(motivos)}", flush=True)
        sorteados = _sortear(seed_dados)
        for min_pts in (4, 5):
            for eps in (4.5, 5.0, 5.5, 6.0):
                pontos, grupo = _antecipar_borda(*sorteados, eps, min_pts)
                resumo = _avaliar_dbscan(pontos, grupo, eps, min_pts)
                if isinstance(resumo, str):
                    motivos[resumo] += 1
                    continue
                kmeans = _procurar_seed_kmeans(pontos, grupo)
                if kmeans is None:
                    motivos["sem seed de k-means"] += 1
                    continue
                DADOS.mkdir(exist_ok=True)
                csv = "id,x1,x2\n" + "".join(f"{i},{x},{y}\n" for i, (x, y) in enumerate(pontos))
                (DADOS / "pontos.csv").write_text(csv, encoding="utf-8", newline="\n")
                parametros = {
                    "k": K, "seed": kmeans[1], "eps": eps, "minPts": min_pts,
                    "largura": LARGURA, "altura": ALTURA, "seed_dos_dados": seed_dados,
                }
                (DADOS / "parametros.json").write_text(
                    json.dumps(parametros, indent=2) + "\n", encoding="utf-8", newline="\n")
                print(f"n={len(pontos)} {parametros} iteracoes={kmeans[2]} {resumo}")
                return
    raise SystemExit("Nenhum dataset atendeu às condições")


if __name__ == "__main__":
    if "--gerar" in sys.argv:
        gerar()
    else:
        print(__doc__)
