# Animações para os slides

Mídias de 1664×736 para a área do gráfico (barra e título ficam no PowerPoint).

```bash
cd slides
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python scripts/render.py            # todas as cenas
.venv/Scripts/python scripts/render.py KO3        # uma cena (ou um bloco: KO)
.venv/Scripts/python scripts/verificar_java.py    # confere os rótulos com o Java
```

Saída em `saida/<bloco>/`: `NN_nome.mp4` e o quadro final em `NN_nome.png`. Cada vez que um
balão aparece a animação é cortada, e a cena sai em trechos (`NN_nome_1`, `NN_nome_2`, ...),
para a apresentação avançar só no clique.

| Bloco | Conteúdo | Cenas |
|---|---|---|
| KO | k-means original (`KMeansClassico`) | 11 |
| KP | k-means paralelo, 2 threads (`KMeansClustering`, quadro da variante S), comparação 1 × 2 × 4 | 8 |
| DO | DBSCAN original (`DBSCANClassico`) | 7 |
| DP | DBSCAN paralelo, 2 threads (`DBSCANClusteringS`), disputa de CAS com 4, comparação 1 × 2 × 4 | 8 |

Cada cena (e cada trecho) começa no quadro em que a anterior termina, exceto a disputa de CAS (DP5) e as
comparações (KP8, DP8), que são quadros à parte.

O dataset (`dados/`) é fictício e foi escolhido para ser didático, inclusive a seed do
k-means; `scripts/dataset.py --gerar` o recria. As threads são simuladas: as animações
mostram a divisão do trabalho, não tempos reais.
