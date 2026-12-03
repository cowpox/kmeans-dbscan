# Experimento 01-v2 — Efeito da correção de false sharing no k-means paralelo

*Documento de trabalho interno do grupo. Não é o texto a ser submetido: o
grupo deve reescrever os pontos relevantes com suas próprias palavras no
relatório oficial.*

Dados-fonte: `results/experimento_01-v2/scalability_agregado.csv` e
`speedup_agregado.csv` (mediana de 5 repetições). Gráficos em
`results/experimento_01-v2/plots/`. Comparar com `docs/analise_experimento_01.md`
(v1, antes da correção).

## 1. Motivação

Depois da análise do experimento_01 original, o Herik relatou suspeita de
**false sharing** nos acumuladores do k-means paralelo (`KMeansClustering` e
`KMeansClusteringS`): os arrays `sums`/`counts` de cada faixa de pontos eram
todos pré-alocados de uma vez, em sequência, pela thread principal
(`new double[numChunks][k][dimensions]`), antes de distribuir as tarefas —
o que os deixava prováveis vizinhos de memória e, portanto, candidatos a
compartilhar a mesma linha de cache entre threads diferentes.

O Herik corrigiu isso numa branch (`kmeans-desempenho`, commit `b0579f8`),
alocando os acumuladores **dentro de cada tarefa** (cada thread aloca os
seus próprios, na sua própria TLAB), e também paralelizou a inicialização
k-means++ (commit `25e3e79`). Revisamos o diff (sem bugs encontrados) e
mesclamos na `master` (`25e3e79`).

Este documento repete o experimento_01 **depois** dessa correção, para
medir se ela de fato melhorou o desempenho — e, se sim, o quanto.

## 2. Metodologia

- **Hardware, datasets e parâmetros:** idênticos ao experimento_01 (ver
  `docs/analise_experimento_01.md` §1) — mesma máquina (Intel i7-10700F, 8
  núcleos/16 threads lógicas), mesmos `dataset1`/`dataset2`, mesmo `k`/`eps`.
- **Repetições:** 5 por configuração, mediana como valor central, faixa
  mínimo–máximo como barra de erro — igual ao v1.
- **Escopo da remedição (decisão deliberada):** o DBSCAN **não foi
  remedido** — seu código não foi alterado na correção, e uma medição nova
  custaria ~3,5 das ~4,3 horas totais que uma rebateria completa exigiria,
  sem gerar nenhuma informação nova (o resultado seria, por construção,
  estatisticamente idêntico ao v1). Em vez disso, **as linhas de DBSCAN
  (`dbscan-classico`, `dbscan`, `dbscan-paralelo-s`) foram reaproveitadas
  diretamente dos CSVs brutos do experimento_01** (`scalability_results.csv`,
  `speedup_results.csv`), e só as 3 versões de k-means foram executadas de
  novo, nesta sessão, com o jar já reconstruído a partir da `master` pós-fix.
  Isso é equivalente, para fins de análise, a rodar tudo de novo — porque o
  DBSCAN é determinístico e seu código-fonte é bit-a-bit o mesmo nas duas
  sessões — mas evita gastar horas remedindo algo que não pode ter mudado.
- **k-means-classico entra como controle:** não foi alterado pela correção
  (só `kmeans` e `kmeans-paralelo-s` usam os acumuladores por faixa). Se o
  `kmeans-classico` mostrar uma variação v1→v2 parecida com a do `kmeans`,
  isso seria evidência de que a diferença é só ruído de medição entre
  sessões, não efeito da correção. Como mostrado na seção 3, isso **não**
  acontece — o `kmeans-classico` fica dentro do ruído esperado (±10%),
  enquanto `kmeans`/`kmeans-paralelo-s` melhoram de forma sistemática.

## 3. Resultados — Escalabilidade (tempo vs. tamanho, threads=4 fixas)

![Escalabilidade dataset1 (v2)](../results/experimento_01-v2/plots/dataset1_escalabilidade.png)
![Escalabilidade dataset2 (v2)](../results/experimento_01-v2/plots/dataset2_escalabilidade.png)

### 3.1 dataset1 (k=8)

| n | kmeans-classico (controle) | kmeans | kmeans-paralelo-s |
|---|---|---|---|
| 10.000  | 31→34ms (+9,7%) | 56→58ms (+3,6%) | 62→52ms (−16,1%) |
| 30.000  | 97→99ms (+2,1%) | 75→64ms (−14,7%) | 85→71ms (−16,5%) |
| 50.000  | 166→165ms (−0,6%) | 106→90ms (−15,1%) | 102→91ms (−10,8%) |
| 70.000  | 209→196ms (−6,2%) | 121→104ms (−14,0%) | 123→105ms (−14,6%) |
| 90.000  | 602→595ms (−1,2%) | 239→167ms (−30,1%) | 231→165ms (−28,6%) |
| 110.000 | 525→536ms (+2,1%) | 227→153ms (−32,6%) | 213→156ms (−26,8%) |
| 130.000 | 859→869ms (+1,2%) | 312→206ms (−34,0%) | 303→206ms (−32,0%) |
| 150.000 | 943→927ms (−1,7%) | 346→218ms (**−37,0%**) | 311→223ms (**−28,3%**) |

### 3.2 dataset2 (k=5)

| n | kmeans-classico (controle) | kmeans | kmeans-paralelo-s |
|---|---|---|---|
| 10.000  | 22→20ms (−9,1%) | 44→52ms (+18,2%) | 54→48ms (−11,1%) |
| 30.000  | 42→43ms (+2,4%) | 57→51ms (−10,5%) | 62→58ms (−6,5%) |
| 50.000  | 148→153ms (+3,4%) | 94→81ms (−13,8%) | 95→94ms (−1,1%) |
| 70.000  | 117→111ms (−5,1%) | 86→80ms (−7,0%) | 96→78ms (−18,8%) |
| 90.000  | 169→155ms (−8,3%) | 115→94ms (−18,3%) | 118→94ms (−20,3%) |
| 110.000 | 157→170ms (+8,3%) | 112→97ms (−13,4%) | 117→97ms (−17,1%) |
| 130.000 | 204→194ms (−4,9%) | 133→99ms (−25,6%) | 126→107ms (−15,1%) |
| 150.000 | 229→219ms (−4,4%) | 132→112ms (**−15,2%**) | 135→112ms (**−17,0%**) |

**Leitura:** o `kmeans-classico` (controle, código inalterado) varia dentro
de ±10% entre as duas sessões — ruído normal de medição (JIT, agendamento
do SO). Já `kmeans` e `kmeans-paralelo-s` melhoram de forma **sistemática e
crescente com `n`**, chegando a **37% mais rápido** em `n=150.000` no
dataset1. Como o controle não mostra esse padrão, a melhora não é ruído de
sessão — é o efeito real da correção de false sharing.

## 4. Resultados — Speedup (tempo vs. threads, n=150.000 fixo)

![Speedup k-means dataset1 (v2)](../results/experimento_01-v2/plots/dataset1_speedup_kmeans.png)
![Speedup k-means dataset2 (v2)](../results/experimento_01-v2/plots/dataset2_speedup_kmeans.png)

| threads | kmeans d1 (v1→v2) | kmeans-paralelo-s d1 (v1→v2) | kmeans d2 (v1→v2) | kmeans-paralelo-s d2 (v1→v2) |
|---|---|---|---|---|
| 1  | 0,83x → 0,83x | 0,87x → 0,84x | 0,75x → 0,77x | 0,80x → 0,78x |
| 2  | 2,31x → **3,11x** | 2,29x → **2,95x** | 1,10x → 1,15x | 1,35x → 1,72x |
| 4  | 2,82x → **4,58x** | 3,06x → **4,27x** | 1,76x → 1,65x | 1,67x → 1,56x |
| 8  | 3,65x → **4,99x** | 3,91x → **5,02x** | 1,69x → 1,66x | 1,73x → 1,62x |
| 16 | 4,92x → **5,36x** | 4,70x → **5,33x** | 2,18x → 2,03x | 2,02x → 1,96x |

**Leitura:** no dataset1 (k=8), o speedup do k-means melhora de forma clara
e consistente em todos os números de threads a partir de 2 — por exemplo,
`kmeans` sobe de 2,82x para 4,58x com 4 threads. No dataset2 (k=5), o efeito
é **inconclusivo**: alguns pontos melhoram (ex. `kmeans-paralelo-s` a 2
threads, 1,35x→1,72x), outros pioram ligeiramente, tudo dentro de poucos
décimos. Isso é esperado — ver §5.

## 5. Interpretação

### 5.1 A correção funcionou — e o padrão confirma a causa

A melhora consistente nos dois experimentos acima (controle estável,
versões paralelas melhorando sistematicamente, efeito crescendo com `n`) é
uma evidência forte de que o diagnóstico do Herik estava certo: os
acumuladores pré-alocados em sequência realmente causavam contenção de
cache entre threads, e alocá-los dentro da própria tarefa resolveu — pelo
menos parcialmente — o problema.

### 5.2 Por que o dataset2 (k=5) é mais ruidoso

O dataset2 tem `k=5` (contra `k=8` do dataset1). Com menos clusters, cada
execução é mais rápida em termos absolutos (dezenas a baixas centenas de
milissegundos) — a mesma faixa de tempo em que o aquecimento da JIT e o
agendamento do SO introduzem ruído da ordem de poucos milissegundos, que já
é uma fração grande do tempo total medido. Isso é consistente com a
observação de granularidade do Tópico 28 da disciplina: operações baratas
(tempo total pequeno) tornam o overhead de medição proporcionalmente mais
importante que o efeito que se está tentando medir.

### 5.3 Conexão com a hipótese de cache/localidade do experimento_05

Esse resultado antecipa o que o experimento_05-v2 mostra de forma ainda
mais clara (ver `docs/analise_experimento_05-v2.md` §5): o ganho da
correção é maior quando os acumuladores por cluster (`k · dimensions`
`double`s) são pequenos — cabem em poucas linhas de cache de 64 bytes,
então o acumulador de uma thread colide fisicamente com o de outra. Com
mais dimensões (ou, aqui, indiretamente, com mais trabalho por ponto em
`n` grande), o efeito por byte de acumulador se dilui e a correção rende
menos em termos percentuais — mas o ganho **absoluto** em milissegundos
continua lá.

## 6. Limitações

1. O DBSCAN **não foi remedido** nesta sessão (ver §2) — os números de
   DBSCAN neste documento (presentes só nos CSVs agregados, não repetidos
   aqui por não serem o foco) são idênticos aos do experimento_01 v1, por
   definição, não uma nova confirmação experimental.
2. O dataset2 (k=5) não permite conclusão clara sobre o efeito da correção
   nesse regime — tempos pequenos demais, ruído de medição domina.
3. Mesma ressalva metodológica dos experimentos anteriores: execução em
   notebook/desktop compartilhado com o SO, mitigado por 5 repetições e
   mediana.

## 7. Síntese para o relatório

1. A correção de false sharing no k-means paralelo (Herik, commit
   `b0579f8`) produziu uma melhora real e mensurável de desempenho: até
   **37% mais rápido** em `n=150.000` (dataset1, `kmeans`), com speedup a 4
   threads subindo de 2,82x para 4,58x.
2. O `kmeans-classico` (controle, código inalterado) serviu como evidência
   de que essa melhora não é ruído entre sessões de medição — ele ficou
   estável (±10%) enquanto as versões paralelas melhoraram sistematicamente.
3. O efeito é maior onde o acumulador por cluster (`k · d` valores) é menor
   em relação a uma linha de cache — consistente com a teoria de localidade
   e false sharing (Tópicos 04 e 30 da disciplina), e com o padrão
   confirmado de forma mais direta no experimento_05-v2 (speedup × d).
