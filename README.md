# kmeans-dbscan

Trabalho do Semestre da disciplina Computação Escalável (UEL, prof. Larissa C.
Shimomura): k-means e DBSCAN em Java, em versões sequenciais e paralelas
(memória compartilhada, `ExecutorService`), com análise de escalabilidade.

## Integrantes

| Dupla | Algoritmo |
|---|---|
| Herik Daurizio Ricardo, Julia Yokoyama Massaki | k-means |
| Adriano Lúcio Uchôa Brandão, Sofia Gutschow Casal | DBSCAN |

## Versões implementadas

| `--algoritmo` | Descrição |
|---|---|
| `kmeans-classico` | sequencial (Lloyd com k-means++) |
| `kmeans` | atribuição paralela, redução sequencial |
| `kmeans-paralelo-s` | atribuição e redução paralelas |
| `dbscan-classico` | sequencial, expansão por fila |
| `dbscan` | paralelo, union-find com `synchronized` |
| `dbscan-paralelo-s` | paralelo, união local e fusão com *compare-and-set* |

## Requisitos

- JDK 17 ou superior (os testes do relatório usaram Java 24)
- Maven 3.8 ou superior
- Python 3.10 ou superior
- Bash **4 ou superior** para os scripts `.sh` (no Windows, Git Bash)

No macOS, o Bash do sistema é o 3.2, que não executa os scripts. Instale uma versão
atual com o [Homebrew](https://brew.sh) e confira antes de rodar:

```bash
brew install bash maven
bash --version          # deve mostrar 4 ou superior
```

Todos os comandos abaixo partem da raiz do repositório.

## Ambiente Python

Crie um ambiente virtual e mantenha-o ativado ao rodar os scripts `.py`:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows (Git Bash): source .venv/Scripts/activate
pip install -r scripts/requirements.txt
```

No Windows, use `python` no lugar de `python3`.

## Compilar

```bash
mvn clean package
```

Gera `target/kmeans-dbscan.jar`.

## Executar um algoritmo

```bash
python scripts/generate_datasets.py      # cria os dados em data/

java -jar target/kmeans-dbscan.jar \
     --algoritmo kmeans-paralelo-s --entrada data/dataset1_full.csv \
     --tamanho 50000 --threads 4 --params "k=8"
```

| Argumento | Significado |
|---|---|
| `--algoritmo` | uma das seis versões acima (obrigatório) |
| `--entrada` | CSV `id,x1,...,xn`, com ou sem cabeçalho (obrigatório) |
| `--params` | k-means: `k=8` (opcionais `seed`, `maxIter`, `tol`); DBSCAN: `eps=0.2;minPts=10` |
| `--tamanho` | usa apenas os N primeiros pontos |
| `--threads` | número de threads (padrão: núcleos da máquina) |
| `--saida` | grava `id,cluster` de cada ponto |
| `--dataset-nome`, `--resultados-csv` | acrescentam uma linha com o tempo ao CSV informado |

Somente a chamada ao algoritmo é cronometrada. A leitura do arquivo, a criação do
objeto do *pool* e a inicialização da JVM ficam de fora.

## Datasets

`generate_datasets.py` cria dois conjuntos sintéticos de 150.000 pontos em 2D,
com sementes fixas:

| Arquivo | Grupos | Forma | Parâmetros usados |
|---|---|---|---|
| `data/dataset1_full.csv` | 8 | isotrópicos, desvio 1,0 | `k=8`; `eps=0.2;minPts=10` |
| `data/dataset2_full.csv` | 5 | anisotrópicos, desvios de 0,4 a 2,0 | `k=5`; `eps=0.15;minPts=10` |

## Reproduzir os testes do relatório

Cada configuração foi executada **5 vezes**, e o relatório usa a mediana. Os
scripts acrescentam linhas ao CSV bruto; apague o arquivo antes de uma nova
bateria. Feche os outros programas durante as medições. A bateria completa leva
algumas horas, quase todo o tempo no DBSCAN.

### 1. Tempo por tamanho (obrigatório)

8 tamanhos (10 mil a 150 mil), 2 datasets, 6 versões, 4 threads.

```bash
mvn clean package
python scripts/generate_datasets.py

rm -f results/scalability_results.csv
for i in 1 2 3 4 5; do bash scripts/run_scalability_tests.sh; done

python scripts/aggregate_results.py \
       --csv results/scalability_results.csv --out results/scalability_agregado.csv
```

O número de threads pode ser alterado com `THREADS=8 bash scripts/run_scalability_tests.sh`.

### 2. Tempo por número de threads

150 mil pontos, 1, 2, 4, 8 e 16 threads.

```bash
rm -f results/speedup_results.csv
for i in 1 2 3 4 5; do bash scripts/run_speedup_tests.sh; done

python scripts/aggregate_results.py \
       --csv results/speedup_results.csv --out results/speedup_agregado.csv
```

### 3. Figuras do relatório

Os comandos abaixo usam os resultados versionados. Para usar uma nova medição,
troque os caminhos pelos CSVs agregados gerados acima.

```bash
ESC=results/experimento_01-v2/scalability_agregado.csv

python scripts/plot_results.py --csv $ESC --out-dir relatorio/fig --log \
       --algoritmos kmeans-classico,dbscan-classico --sufixo _classicos_log \
       --titulo "Análise de Escalabilidade — {dataset} (versões clássicas)"

python scripts/plot_results.py --csv $ESC --out-dir relatorio/fig --log \
       --algoritmos kmeans-paralelo-s,dbscan-paralelo-s --sufixo _paralelos_log \
       --titulo "Análise de Escalabilidade — {dataset} (paralelas-S, 4 threads)"

python scripts/plot_speedup.py --csv results/experimento_01-v2/speedup_agregado.csv \
       --out-dir relatorio/fig --compacto

python scripts/plot_datasets.py --out relatorio/fig/datasets.png
```

### 4. Avaliações complementares

Os scripts abaixo **escrevem em `results/experimento_*`**, onde estão os
resultados versionados.

**Qualidade (ARI e NMI) nos dois datasets**

```bash
bash scripts/run_quality_tests.sh
python scripts/evaluate_clustering_quality.py
```

**Qualidade conforme o número de dimensões**

```bash
python scripts/generate_dim_datasets.py
python scripts/calibrate_eps_by_dimension.py
bash scripts/run_dim_tests.sh
python scripts/evaluate_dim_quality.py
bash scripts/run_dim_kmeans_seeds.sh              # k-means com 5 sementes
python scripts/evaluate_kmeans_seed_variance.py
```

**Speedup com 2 e 50 dimensões** (o script já faz as 5 repetições)

```bash
python scripts/generate_speedup_dim_datasets.py
python scripts/calibrate_eps_speedup.py
rm -f results/experimento_05/speedup_dim_results.csv
bash scripts/run_speedup_dim_tests.sh
python scripts/aggregate_results.py \
       --csv results/experimento_05/speedup_dim_results.csv \
       --out results/experimento_05/speedup_dim_agregado.csv
```

### Conferência dos três k-means

Imprime o *hash* dos rótulos das três versões numa grade de casos; em cada caso,
os três valores devem ser iguais.

```bash
# Windows usa ";" no classpath; Linux e macOS usam ":"
java -cp "target/classes;target/test-classes" br.uel.ce.clustering.kmeans.KMeansVerificacao
```

## Resultados versionados

| Pasta em `results/` | Conteúdo |
|---|---|
| `experimento_01-v2` | tempo por tamanho e por threads (usado no relatório) |
| `experimento_01` | medição anterior à última versão do k-means |
| `experimento_02` | qualidade nos dois datasets |
| `experimento_03`, `experimento_04` | qualidade conforme a dimensão |
| `experimento_05-v2` | speedup com 2 e 50 dimensões (usado no relatório) |
| `experimento_05` | medição anterior à última versão do k-means |

Em `experimento_01-v2` e `experimento_05-v2`, somente o k-means foi medido de
novo; as linhas do DBSCAN, cujo código não mudou, são as da medição anterior.

## Estrutura do repositório

```
├── pom.xml
├── src/main/java/br/uel/ce/clustering/
│   ├── Main.java            # interface de execução comum
│   ├── common/              # contrato dos algoritmos, leitura e escrita
│   ├── kmeans/              # três versões do k-means
│   └── dbscan/              # três versões do DBSCAN
├── src/test/java/           # conferência e benchmark do k-means
├── scripts/                 # dados, testes, agregação e gráficos
├── data/                    # datasets gerados (não versionados)
├── results/                 # tempos, qualidade e gráficos
├── relatorio/               # relatorio_final.tex, PDF e figuras
├── slides/                  # animações da apresentação
└── docs/                    # registro do projeto, análises e revisão de literatura
```

O relatório está em [relatorio/relatorio_final.pdf](relatorio/relatorio_final.pdf).
A revisão de literatura está em `docs/revisao-literatura/`.

## Declaração de uso de IA

Usamos modelos da família Claude (Anthropic), entre eles o Claude Sonnet 5.5 e o
Claude Opus 5.5, por meio do Claude Code, em plano pago, para:

- **pesquisa e revisão de literatura:** `docs/revisao-literatura/`;
- **códigos auxiliares:** `DatasetReader.java`, `ResultWriter.java`, `Main.java`,
  `scripts/` e `slides/`;
- **revisão de erros** de execução, concorrência e desempenho nos pacotes
  `kmeans` e `dbscan`;
- **análise, redação e revisão** do relatório, com conferência de números e
  citações.

Os dados são sintéticos, e nenhum dado pessoal foi enviado. Não houve uso de
planos gratuitos. Os autores revisaram o conteúdo e respondem integralmente por
ele. A versão completa está no Apêndice A do relatório.
