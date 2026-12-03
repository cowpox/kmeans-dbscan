# Experimento 05-v2 — Efeito da correção de false sharing, variando a dimensionalidade

*Documento de trabalho interno do grupo. Não é o texto a ser submetido: o
grupo deve reescrever os pontos relevantes com suas próprias palavras no
relatório oficial.*

Dados-fonte: `results/experimento_05-v2/speedup_dim_agregado.csv` (mediana
de 5 repetições). Gráficos em `results/experimento_05-v2/plots/`. Comparar
com `docs/analise_experimento_05.md` (v1, antes da correção) e com
`docs/analise_experimento_01-v2.md` (mesma correção, datasets originais).

## 1. Motivação

O experimento_01-v2 mostrou que a correção de false sharing no k-means
paralelo (Herik, commit `b0579f8`, mesclado em `25e3e79`) melhora o
desempenho, e que o ganho parece maior quando o acumulador por cluster
(`k · dimensions` valores de `double`) é pequeno — cabe em poucas linhas
de cache, favorecendo a colisão entre threads antes da correção.

O experimento_05 original varia justamente a dimensionalidade (`d=2` e
`d=50`, mesmo `k=8`), então é o lugar certo para testar essa previsão de
forma controlada: **se a hipótese de cache estiver certa, o ganho da
correção deve ser maior em `d=2` (acumulador de 16 `double`s = 128 bytes,
2 linhas de cache) do que em `d=50` (acumulador de 400 `double`s = 3.200
bytes, 50 linhas de cache — colisão entre threads bem mais rara).**

## 2. Metodologia

- **Idêntica ao experimento_05 original** (ver `docs/analise_experimento_05.md`
  §2): datasets `informativa_d2`/`informativa_d50` (n=150.000 para
  k-means), `k=8`, 5 threads (1/2/4/8/16), 5 repetições, mediana.
- **Mesma decisão de escopo do experimento_01-v2**: o DBSCAN não foi
  remedido (código inalterado); as linhas de `dbscan-classico`, `dbscan` e
  `dbscan-paralelo-s` foram reaproveitadas diretamente do
  `speedup_dim_results.csv` do experimento_05 original. Só as 3 versões de
  k-means foram executadas de novo nesta sessão.

## 3. Resultados — Speedup do k-means (n=150.000 fixo)

![Speedup k-means d=2 (v2)](../results/experimento_05-v2/plots/d2_speedup_kmeans.png)
![Speedup k-means d=50 (v2)](../results/experimento_05-v2/plots/d50_speedup_kmeans.png)

### 3.1 d=2 (acumulador pequeno: k·d = 16 valores, ~128 bytes)

| threads | kmeans (v1→v2) | kmeans-paralelo-s (v1→v2) |
|---|---|---|
| 1  | 0,81x → 0,89x | 0,83x → 0,85x |
| 2  | 1,58x → **3,18x** | 2,36x → **3,10x** |
| 4  | 2,80x → **4,31x** | 3,04x → **3,49x** |
| 8  | 3,38x → **4,29x** | 3,94x → **4,55x** |
| 16 | 4,78x → 4,59x | 4,67x → 4,61x |

### 3.2 d=50 (acumulador grande: k·d = 400 valores, ~3.200 bytes)

| threads | kmeans (v1→v2) | kmeans-paralelo-s (v1→v2) |
|---|---|---|
| 1  | 0,91x → 1,00x | 1,00x → 0,96x |
| 2  | 1,83x → 1,80x | 1,71x → 1,75x |
| 4  | 2,85x → 3,33x | 3,05x → 3,35x |
| 8  | 4,69x → 4,96x | 4,68x → 4,54x |
| 16 | 6,06x → 6,10x | 5,55x → **6,13x** |

**Leitura direta:** em `d=2`, o speedup melhora de forma grande e
sistemática até 8 threads (ex. `kmeans` a 4 threads: 2,80x→4,31x, um ganho
de +1,51). Em `d=50`, a melhora é bem mais modesta e mista (ganhos típicos
de +0,1 a +0,5, com algumas quedas pequenas dentro do ruído) — exatamente
o padrão que a hipótese de cache previa.

## 4. Comparação direta do tamanho do ganho por dimensão

| | Δ speedup médio (threads 2–8), `kmeans` | Δ speedup médio (threads 2–8), `kmeans-paralelo-s` |
|---|---|---|
| d=2  | **+1,34** | **+0,60** |
| d=50 | +0,24 | +0,07 |

(Δ médio calculado sobre os 3 pontos intermediários — 2, 4 e 8 threads —
onde o efeito de false sharing tem mais chance de se expressar sem ser
dominado pelo overhead de 1 thread ou pela saturação de 16 threads.)

O ganho em `d=2` é **5 a 9 vezes maior** que em `d=50`, tanto para `kmeans`
quanto para `kmeans-paralelo-s`.

## 5. Interpretação

### 5.1 A previsão da teoria de cache se confirma empiricamente

Essa é a confirmação mais direta, nos dois experimentos de remedição, da
hipótese levantada depois da revisão de código do Herik: o ganho da
correção de false sharing **depende do tamanho do acumulador por thread**,
e esse tamanho é `k · dimensions · 8 bytes`. Com `d=2`, esse acumulador
(128 bytes) cabe em só 2 linhas de cache de 64 bytes — e, antes da
correção, acumuladores de faixas vizinhas quase certamente compartilhavam
alguma dessas linhas. Com `d=50`, o acumulador (3.200 bytes, 50 linhas de
cache) é grande o bastante para que a colisão, quando ocorre, afete uma
fração muito menor do total de escritas por ponto.

Essa é exatamente a mesma lógica de **localidade espacial e linha de
cache** dos Tópicos 04 e 30 da disciplina, agora vista do lado inverso do
achado do experimento_05 original (lá, o speedup superlinear do DBSCAN em
alta dimensão foi atribuído a um ganho de localidade do paralelo sobre o
sequencial; aqui, é uma perda de localidade do paralelo *antes* da
correção, que desaparece conforme a dimensão cresce).

### 5.2 Por que o ganho cai um pouco em 16 threads

Em ambas as dimensões, o ganho da correção é menor (ou nulo/negativo) em
16 threads do que em 2-8. Com 16 threads, `n/16 ≈ 9.375` pontos por faixa —
o tempo de atribuição por faixa já é pequeno, e outros overheads (criação
de tarefas, redução sequencial, troca de contexto entre as 16 threads
lógicas da máquina, que tem só 8 núcleos físicos) passam a dominar mais do
que a parcela de tempo afetada por false sharing. Isso é consistente com a
observação geral do Tópico 28 ("o objetivo não é maximizar threads, é
maximizar trabalho útil em paralelo").

## 6. Limitações

1. Mesma ressalva do experimento_05 original: `d=500` não foi medido
   (DBSCAN inviável nessa escala); esta rodada v2 manteve o mesmo recorte
   `d={2,50}`.
2. O DBSCAN não foi remedido (ver §2) — a comparação v1→v2 deste documento
   é só sobre k-means.
3. A divisão Δ speedup por dimensão (§4) usa só 2 pontos de dimensão (2 e
   50); não sabemos se a relação é linear, logarítmica ou outra em função
   de `d` — só que o ganho cai bastante entre esses dois pontos.
4. Mesma ressalva de ruído de medição das outras análises: 5 repetições e
   mediana mitigam, mas não eliminam, variação entre execuções.

## 7. Síntese para o relatório

1. A correção de false sharing do k-means paralelo rende um ganho de
   speedup **5 a 9 vezes maior em baixa dimensão (d=2) do que em alta
   dimensão (d=50)** — confirmando que o mecanismo por trás do bug era
   realmente contenção de cache em acumuladores pequenos, não outro efeito.
2. Esse resultado, combinado com o do experimento_01-v2 (mesma correção,
   datasets originais, também d=2), e com o achado original do
   experimento_05 (speedup superlinear do DBSCAN em alta dimensão, por
   razões de localidade), dá ao grupo um conjunto consistente de evidências
   sobre como localidade de memória e cache afetam diretamente o
   desempenho de algoritmos paralelos de memória compartilhada — indo bem
   além do que o enunciado do trabalho pedia.
3. Prática recomendada para o relatório: usar os três documentos
   (`analise_experimento_01.md`→`01-v2.md` e `05.md`→`05-v2.md`) como um
   arco narrativo: descoberta do speedup superlinear → hipótese de cache →
   correção de um bug real de false sharing → confirmação quantitativa da
   hipótese ao variar a dimensão.
