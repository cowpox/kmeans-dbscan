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


def plot_dataset(df, dataset_nome, out_path, log=False, titulo=None, compacto=False):
    subset = df[df["dataset"] == dataset_nome].sort_values("tamanho_dataset")
    tem_min_max = "tempo_min_ms" in subset.columns and "tempo_max_ms" in subset.columns
    fig, ax = plt.subplots(figsize=(4.8, 3.5) if compacto else (8, 5))
    for algoritmo, grupo in subset.groupby("algoritmo"):
        if tem_min_max:
            erro = [grupo["tempo_execucao_ms"] - grupo["tempo_min_ms"],
                    grupo["tempo_max_ms"] - grupo["tempo_execucao_ms"]]
            ax.errorbar(grupo["tamanho_dataset"], grupo["tempo_execucao_ms"], yerr=erro,
                        marker="o", label=algoritmo, capsize=3)
        else:
            ax.plot(grupo["tamanho_dataset"], grupo["tempo_execucao_ms"], marker="o", label=algoritmo)
    ax.set_xlabel("Tamanho do dataset (número de pontos)")
    if log:
        ax.set_yscale("log")
        ax.set_ylabel("Tempo (ms, escala log)" if compacto
                      else "Tempo de execução (ms) — escala log")
        ax.grid(True, which="minor", alpha=0.3)
    else:
        ax.set_ylabel("Tempo de execução (ms)")
    sufixo_titulo = " (escala log em Y)" if log else ""
    ax.set_title(titulo or f"Análise de Escalabilidade — {dataset_nome}{sufixo_titulo}")
    if compacto:
        ax.set_xlabel("Tamanho (mil pontos)")
        ax.xaxis.set_major_formatter(lambda v, _: f"{v / 1000:.0f}")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=250 if compacto else 150)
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
    parser.add_argument("--compacto", action="store_true",
                        help="Figura menor, para as letras continuarem legíveis em grade no relatório")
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
                     log=args.log, titulo=titulo, compacto=args.compacto)


if __name__ == "__main__":
    main()
