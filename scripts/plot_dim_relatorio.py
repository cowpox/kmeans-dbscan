#!/usr/bin/env python3
"""
Figura do relatório final sobre o efeito do número de atributos na qualidade:
ARI contra o rótulo de origem, em dois painéis.

(a) todas as dimensões informativas, de 1 a 1000 (experimento_04 de 1 a 10,
    experimento_03 acima de 10);
(b) 2 dimensões informativas mais dimensões de ruído, de 2 a 10 no total
    (experimento_04).

k-means: mediana de 5 sementes, barras do mínimo ao máximo. DBSCAN: uma
execução (determinístico).

Script de geração de gráficos: uso de IA permitido pelas regras da disciplina.
"""
import argparse

import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter

plt.rcParams["font.size"] = 14

# mesmas cores dos gráficos de escalabilidade e speedup do relatório
CORES = {"dbscan": "#1f77b4", "kmeans": "#ff7f0e"}
ALGORITMOS = ["dbscan-paralelo-s", "kmeans-paralelo-s"]


def desenhar(ax, df):
    for algoritmo in ALGORITMOS:
        grupo = df[df["algoritmo"] == algoritmo].sort_values("dimensao")
        estilo = {"marker": "o", "label": algoritmo, "linewidth": 2, "markersize": 6,
                  "color": CORES[algoritmo.split("-")[0]]}
        if grupo["ari_min"].notna().any():
            erro = [grupo["ari"] - grupo["ari_min"], grupo["ari_max"] - grupo["ari"]]
            ax.errorbar(grupo["dimensao"], grupo["ari"], yerr=erro, capsize=3, **estilo)
        else:
            ax.plot(grupo["dimensao"], grupo["ari"], **estilo)
    ax.set_ylim(-0.03, 1.05)
    ax.grid(True, alpha=0.8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exp03", default="results/experimento_03/qualidade_por_dimensao_com_seeds.csv")
    parser.add_argument("--exp04", default="results/experimento_04/qualidade_por_dimensao_d1_10_com_seeds.csv")
    parser.add_argument("--out", default="relatorio/fig/ari_vs_dimensao.png")
    args = parser.parse_args()

    exp03 = pd.read_csv(args.exp03)
    exp04 = pd.read_csv(args.exp04)

    informativa = pd.concat([
        exp04[exp04["variante"] == "informativa"],
        exp03[(exp03["variante"] == "informativa") & (exp03["dimensao"] > 10)],
    ])
    ruido = exp04[(exp04["variante"] == "ruido") & (exp04["dimensao"] >= 2)]

    fig, (ax_a, ax_b) = plt.subplots(1, 2, figsize=(9.6, 4.4), sharey=True)

    desenhar(ax_a, informativa)
    ax_a.set_xscale("log")
    ticks = [1, 2, 5, 10, 50, 100, 1000]
    ax_a.set_xticks(ticks)
    ax_a.xaxis.set_major_formatter(ScalarFormatter())
    ax_a.minorticks_off()
    ax_a.set_xlabel("Dimensões (escala log)")
    ax_a.set_ylabel("ARI")
    ax_a.set_title("(a) Dimensões informativas", fontsize=plt.rcParams["font.size"], pad=10)

    desenhar(ax_b, ruido)
    ax_b.set_xticks(range(2, 11))
    ax_b.set_xlabel("Dimensões (2 informativas + ruído)")
    ax_b.set_title("(b) Dimensões de ruído", fontsize=plt.rcParams["font.size"], pad=10)
    ax_b.legend(loc="upper right")

    fig.tight_layout()
    fig.savefig(args.out, dpi=150)
    print(f"Salvo: {args.out}")


if __name__ == "__main__":
    main()
