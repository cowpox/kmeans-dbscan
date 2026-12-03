#!/usr/bin/env python3
"""
Gera os 2 gráficos de escalabilidade exigidos pela disciplina (um por dataset),
cada um com as 2 séries (k-means vs. DBSCAN), a partir de
results/scalability_results.csv.

Script de geração de gráficos: uso de IA permitido pelas regras da disciplina.
"""
import argparse
import os

import pandas as pd
import matplotlib.pyplot as plt

plt.rcParams["font.size"] = 14


# Cores padrão do matplotlib, fixas por algoritmo (as mesmas dos gráficos de speedup).
CORES = {"dbscan": "#1f77b4", "kmeans": "#ff7f0e"}


def formatar_milhar(valor, _):
    return f"{valor:,.0f}".replace(",", ".")


def plot_dataset(df, dataset_nome, out_path, log=False, titulo=None):
    subset = df[df["dataset"] == dataset_nome].sort_values("tamanho_dataset")
    tem_min_max = "tempo_min_ms" in subset.columns and "tempo_max_ms" in subset.columns
    # com uma série por algoritmo, cor fixa por algoritmo; com mais séries, o ciclo padrão
    familias = [a.split("-")[0] for a in subset["algoritmo"].unique()]
    cor_fixa = len(familias) == len(set(familias))
    fig, ax = plt.subplots(figsize=(8, 5))
    for algoritmo, grupo in subset.groupby("algoritmo"):
        estilo = {"marker": "o", "label": algoritmo, "linewidth": 2, "markersize": 7}
        if cor_fixa:
            estilo["color"] = CORES[algoritmo.split("-")[0]]
        if tem_min_max:
            erro = [grupo["tempo_execucao_ms"] - grupo["tempo_min_ms"],
                    grupo["tempo_max_ms"] - grupo["tempo_execucao_ms"]]
            ax.errorbar(grupo["tamanho_dataset"], grupo["tempo_execucao_ms"], yerr=erro,
                        capsize=3, **estilo)
        else:
            ax.plot(grupo["tamanho_dataset"], grupo["tempo_execucao_ms"], **estilo)
    tamanhos = sorted(subset["tamanho_dataset"].unique())
    ax.set_xticks(tamanhos, [f"{t // 1000}k" for t in tamanhos])
    ax.set_xlabel("Tamanho do Dataset (Número de Pontos)")
    if log:
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(formatar_milhar)
        ax.set_ylabel("Tempo (ms, escala log)")
    else:
        ax.set_ylabel("Tempo (ms)")
    ax.set_title(titulo or f"Análise de Escalabilidade — {dataset_nome}",
                 fontsize=plt.rcParams["font.size"], pad=10)
    ax.legend(loc="best")
    ax.grid(True, which="major", alpha=0.8)
    if log:
        # linhas intermediárias (2, 3, ..., 9 de cada década) mostram a escala log
        ax.grid(True, which="minor", axis="y", alpha=0.45, linewidth=0.6)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    print(f"Salvo: {out_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="results/scalability_results.csv")
    parser.add_argument("--out-dir", default="results/plots")
    parser.add_argument("--algoritmos", default=None,
                        help="Lista separada por vírgulas (ex.: kmeans-classico,dbscan-classico); "
                             "sem ela, entram todos os algoritmos do CSV")
    parser.add_argument("--log", action="store_true", help="Eixo Y em escala logarítmica")
    parser.add_argument("--sufixo", default="", help="Sufixo do nome do arquivo (ex.: _classicos_log)")
    parser.add_argument("--titulo", default=None,
                        help="Título do gráfico; {dataset} é trocado pelo nome do dataset")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    df = pd.read_csv(args.csv)
    if args.algoritmos:
        escolhidos = [a.strip() for a in args.algoritmos.split(",")]
        faltando = set(escolhidos) - set(df["algoritmo"].unique())
        if faltando:
            raise SystemExit(f"Algoritmos ausentes do CSV: {sorted(faltando)}")
        df = df[df["algoritmo"].isin(escolhidos)]
    for dataset_nome in sorted(df["dataset"].unique()):
        titulo = args.titulo.format(dataset=dataset_nome) if args.titulo else None
        plot_dataset(df, dataset_nome,
                     f"{args.out_dir}/{dataset_nome}_escalabilidade{args.sufixo}.png",
                     log=args.log, titulo=titulo)


if __name__ == "__main__":
    main()
