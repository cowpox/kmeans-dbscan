"""Compara os rótulos das simulações com os do Java sobre o dataset dos slides.

Compila o Java numa pasta temporária (não toca em ``target/``). O Java só expõe os
rótulos finais, então as fases internas não são conferidas aqui; no k-means, variar
``maxIter`` permite comparar iteração por iteração.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import dataset
import sim_dbscan
import sim_kmeans

PROJETO = Path(__file__).resolve().parents[2]
CSV = dataset.DADOS / "pontos.csv"
THREADS = (1, 2, 4)


def compilar(destino):
    fontes = [str(p) for p in (PROJETO / "src" / "main" / "java").rglob("*.java")]
    subprocess.run(["javac", "-encoding", "utf-8", "-d", str(destino), *fontes], check=True)


def rodar(classes, algoritmo, parametros, threads, saida):
    subprocess.run(
        ["java", "-cp", str(classes), "br.uel.ce.clustering.Main",
         "--algoritmo", algoritmo, "--entrada", str(CSV), "--saida", str(saida),
         "--threads", str(threads), "--params", parametros],
        check=True, capture_output=True,
    )
    return [int(linha.split(",")[1]) for linha in saida.read_text().split()[1:]]


def main():
    pontos, p = dataset.carregar()
    falhas, comparacoes = [], 0

    def conferir(nome, java, python):
        nonlocal comparacoes
        comparacoes += 1
        if java != python:
            diferentes = sum(1 for a, b in zip(java, python) if a != b)
            falhas.append(f"{nome}: {diferentes} rótulos diferentes")

    with tempfile.TemporaryDirectory() as pasta:
        classes = Path(pasta) / "classes"
        saida = Path(pasta) / "rotulos.csv"
        compilar(classes)

        iteracoes = len(sim_kmeans.executar(pontos, p["k"], p["seed"]).iteracoes)
        for threads in THREADS:
            execucao = sim_kmeans.executar(pontos, p["k"], p["seed"], threads)
            for it in execucao.iteracoes:
                parametros = f"k={p['k']};seed={p['seed']};maxIter={it.numero}"
                for algoritmo in ("kmeans-classico", "kmeans", "kmeans-paralelo-s"):
                    java = rodar(classes, algoritmo, parametros, threads, saida)
                    conferir(f"{algoritmo} P={threads} iteração {it.numero}", java, it.rotulos)

        parametros = f"eps={p['eps']};minPts={p['minPts']}"
        classico, _ = sim_dbscan.classico(pontos, p["eps"], p["minPts"])
        conferir("dbscan-classico", rodar(classes, "dbscan-classico", parametros, 1, saida), classico)
        for threads in THREADS:
            paralelo = sim_dbscan.paralelo(pontos, p["eps"], p["minPts"], threads)
            java = rodar(classes, "dbscan-paralelo-s", parametros, threads, saida)
            conferir(f"dbscan-paralelo-s P={threads}", java, paralelo.rotulos)

    print(f"{comparacoes} comparações, {len(falhas)} divergências "
          f"(k-means com {iteracoes} iterações)")
    for falha in falhas:
        print("  " + falha)
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
