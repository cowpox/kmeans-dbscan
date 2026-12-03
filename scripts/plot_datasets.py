#!/usr/bin/env python3
"""
Figura dos dois datasets oficiais (150.000 pontos cada), coloridos pelo rótulo
verdadeiro do make_blobs. Os pontos são gerados com as mesmas funções e sementes
de generate_datasets.py, então a figura não depende de data/*.csv existir.

Script de geração de gráficos: uso de IA permitido pelas regras da disciplina.
"""
import argparse
import os
import sys

import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_datasets import MAX_SIZE, gerar_dataset1, gerar_dataset2  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="results/plots/datasets.png")
    parser.add_argument("--n", type=int, default=MAX_SIZE)
    args = parser.parse_args()

    conjuntos = [
        ("dataset1: 8 grupos isotrópicos", gerar_dataset1(args.n)),
        ("dataset2: 5 grupos anisotrópicos", gerar_dataset2(args.n)),
    ]
    fig, eixos = plt.subplots(1, 2, figsize=(10, 4.4))
    for ax, (titulo, (x, y)) in zip(eixos, conjuntos):
        ax.scatter(x[:, 0], x[:, 1], c=y, cmap="tab10", s=0.3, alpha=0.4, linewidths=0,
                   rasterized=True)
        ax.set_title(titulo)
        ax.set_xlabel("x1")
        ax.set_ylabel("x2")
        ax.set_aspect("equal", adjustable="datalim")
        ax.grid(True, alpha=0.3)
    fig.tight_layout()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    fig.savefig(args.out, dpi=200)
    print(f"Salvo: {args.out}")


if __name__ == "__main__":
    main()
