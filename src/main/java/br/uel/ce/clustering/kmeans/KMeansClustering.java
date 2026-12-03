package br.uel.ce.clustering.kmeans;

import br.uel.ce.clustering.common.AlgorithmParams;
import br.uel.ce.clustering.common.ClusteringAlgorithm;
import br.uel.ce.clustering.common.ClusteringResult;
import br.uel.ce.clustering.common.DataPoint;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

/**
 * k-means paralelo por divisão dos dados.
 *
 * Baseado em Dhillon & Modha (2000) para a decomposição paralela, e em Arthur &
 * Vassilvitskii (2007) para o laço de Lloyd e a inicialização k-means++
 *
 * Responsáveis: Herik e Julia.
 *
 * Estratégia (algoritmo de Lloyd, com a etapa de atribuição paralelizada):
 *   1. Inicialização (k-means++): o primeiro centróide é um ponto sorteado uniformemente;
 *      cada seguinte é sorteado com probabilidade proporcional ao quadrado da distância ao
 *      centróide mais próximo já escolhido. O cálculo das distâncias é paralelo, por
 *      faixas; a soma total e o sorteio são sequenciais, na ordem dos pontos. Assim, com a
 *      mesma seed, os centróides iniciais são os mesmos do KMeansClassico para qualquer
 *      numThreads.
 *   2. Divisão dos dados: os pontos são divididos em numThreads faixas seguidas, uma
 *      tarefa por faixa, e as faixas não se sobrepõem.
 *   3. Atribuição (paralela): em cada iteração, cada tarefa do ExecutorService rotula os
 *      seus pontos com o centróide mais próximo (distância euclidiana ao quadrado) e
 *      acumula soma e contagem por cluster em arrays só dela, sem lock nem operação
 *      atômica. Os arrays são alocados dentro da própria tarefa: alocados em sequência
 *      por uma só thread, os de faixas vizinhas podiam dividir a mesma linha de cache
 *      (false sharing).
 *   4. Barreira e redução (sequencial): o laço espera todas as tarefas (Future.get) e
 *      junta as somas parciais sempre na mesma ordem de faixas. Isso mantém o resultado
 *      determinístico, e a ordem fixa das somas em ponto flutuante mantém o resultado
 *      igual a cada execução com o mesmo numThreads.
 *   5. Atualização: cada centróide vira a média (soma / contagem) do seu cluster. Cluster
 *      vazio mantém o centróide anterior.
 *   6. Convergência: repete 3 a 5 até o maior deslocamento de um centróide ser <= tol
 *      (comparado em distância ao quadrado) ou até atingir maxIter. Com tol = 0, para
 *      quando nenhum centróide se move; tol negativo desliga o critério.
 *   No laço, só a atribuição é paralela, pois concentra o custo O(n . k . d); a redução e
 *   a atualização custam O(P . k . d) e ficam como trecho sequencial por iteração.
 *

 * Complexidade temporal por iteração: O(n . k . d / P + P . k . d), com P = numThreads
 * Complexidade da inicialização: O(n . k . d / P + n . k)
 *
 * Parâmetros: idem do KMeansClassico, k, maxIter, seed e tol.
 * 
 * Convenção de rótulos: 0, 1, ..., k-1 = clusters.
 */

public final class KMeansClustering implements ClusteringAlgorithm {

    @Override
    public ClusteringResult run(
            List<DataPoint> dataset,
            AlgorithmParams params,
            ExecutorService executor,
            int numThreads) throws InterruptedException, ExecutionException {

        int n = dataset.size();

        // k = número de clusters; o -1 dispara exception se o k faltar
        int k = params.getInt("k", -1);
        if (k <= 0 || k > n) {
            throw new IllegalArgumentException("K deve estar entre 1 e " + n);
        }
        if (numThreads < 1) {
            throw new IllegalArgumentException("numThreads deve ser >= 1");
        }

        // lim de iteracoes, seed e tol
        int maxIter = params.getInt("maxIter", 100);
        int seed = params.getInt("seed", 123);
        double tolerance = params.getDouble("tol", 1e-4);

        double[][] centroids = initCentroids(dataset, k, new Random(seed), executor, numThreads);
        int dimensions = centroids[0].length;

        // labels = idx do cluster do ponto i
        int[] labels = new int[n];

        // divisão dos dados em faixas, uma tarefa por faixa
        // divisão inteira com arredondamento para cima
        int chunkSize = (n + numThreads - 1) / numThreads;
        // pode haver menos faixas que threads; dado n pequeno
        int numChunks = (n + chunkSize - 1) / chunkSize;

        for (int iteration = 0; iteration < maxIter; iteration++){
            // cada faixa tem seus próprios acumuladores (soma e contagem por cluster), sem lock
            double[][] currentCentroids = centroids;

            List<Future<Partial>> tasks = new ArrayList<>();
            for (int chunk = 0; chunk < numChunks; chunk++){
                // submete uma task por faixa ao executor
                int from = chunk * chunkSize;
                int to = Math.min(n, from + chunkSize);
                // cada task atribui os pontos ao centróide mais próximo
                tasks.add(executor.submit(
                        () -> assignChunk(dataset, currentCentroids, labels, from, to)));
            }
            // espera todas as faixas terminarem antes de recalcular os centróides
            List<Partial> partials = new ArrayList<>();
            for (Future<Partial> task : tasks){
                partials.add(task.get());
            }

            // Junta as somas das faixas na ordem
            double[][] sums = partials.get(0).sums();
            int[] counts = partials.get(0).counts();
            for (int chunk = 1; chunk < numChunks; chunk++){
                for (int c = 0; c < k; c++){
                    counts[c] += partials.get(chunk).counts()[c];
                    // soma por dimensão
                    for (int j = 0; j < dimensions; j++){
                        sums[c][j] += partials.get(chunk).sums()[c][j];
                    }
                }
            }

            // atualização: o novo centróide é a média dos pontos do cluster
            // cluster vazio mantém o centróide anterior
            double[][] newCentroids = new double[k][];
            double maxShift = 0;
                for (int c = 0; c < k; c++){
                    if (counts[c] == 0){
                        newCentroids[c] = centroids[c];
                    } else{
                        newCentroids[c] = new double[dimensions];
                        for (int j = 0; j < dimensions; j++){
                            newCentroids[c][j] = sums[c][j] / counts[c];
                        }
                    }
                    maxShift = Math.max(maxShift, squaredDistance(centroids[c], newCentroids[c]));        
                }
                centroids = newCentroids;

                // Convergiu
                if (tolerance >= 0 && maxShift <= tolerance * tolerance){
                    break;
                }
            }
            return new ClusteringResult(labels, k, 0); // sem ruído

        }
        /**
        * Inicialização k-means++:
        * O primeiro centróide é um ponto escolhido ao acaso, assim como os demais,
        * mas quanto mais longe um ponto está dos centróides já escolhidos, maior
        * a chance de ele ser o próximo.
        */
        
        static double[][] initCentroids(List<DataPoint> dataset, int k, Random random,
                                        ExecutorService executor, int numThreads)
                                        throws InterruptedException, ExecutionException {
            int n = dataset.size();
            double[][] centroids = new double[k][];
            centroids[0] = dataset.get(random.nextInt(n)).getFeatures().clone();
            
            double[] minDistance = new double[n];
            Arrays.fill(minDistance, Double.MAX_VALUE);
            int chunkSize = (n + numThreads - 1) / numThreads;

            for (int c = 1; c < k; c++){
                // apenas o último centróide pode diminuir alguma distância
                double[] last = centroids[c - 1];
                List<Future<?>> tasks = new ArrayList<>();
                for (int start = 0; start < n; start += chunkSize){
                    int from = start;
                    int to = Math.min(n, from + chunkSize);
                    tasks.add(executor.submit(
                            () -> updateMinDistance(dataset, last, minDistance, from, to)));
                }
                for (Future<?> task : tasks){
                    task.get();
                }

                // soma sequencial, na ordem dos pontos, para o sorteio não depender de numThreads
                double total = 0;
                for (int i = 0; i < n; i++){
                    total += minDistance[i];
                }

                // sorteia um valor entre 0 e a soma total das distâncias
                double target = random.nextDouble() * total;
                int chosen = 0;
                // percorre os pontos descontando suas distâncias até o valor zerar;
                // pontos com distância maior ocupam uma fatia maior e são mais prováveis
                while (chosen < n - 1){
                    target -= minDistance[chosen];
                    if (target < 0){
                        break;
                    }
                    chosen++;
                }
                // copia as coordenadas do ponto escolhido como novo centróide
                centroids[c] = dataset.get(chosen).getFeatures().clone();
            }
            return centroids;
        }

        // Atualiza a distância de cada ponto de [from, to) ao centróide mais próximo
        private static void updateMinDistance(List<DataPoint> dataset, double[] centroid,
                                        double[] minDistance, int from, int to){
            for (int i = from; i < to; i++){
                double distance = squaredDistance(dataset.get(i).getFeatures(), centroid);
                minDistance[i] = Math.min(minDistance[i], distance);
            }
        }

        // somas e contagens por cluster de uma faixa de pontos
        record Partial(double[][] sums, int[] counts){}

        // Tarefa de uma faixa: aloca os acumuladores na própria thread (evita false sharing)
        static Partial assignChunk(List<DataPoint> dataset, double[][] centroids, int[] labels,
                                        int from, int to){
            double[][] sums = new double[centroids.length][centroids[0].length];
            int[] counts = new int[centroids.length];
            assignRange(dataset, centroids, labels, from, to, sums, counts);
            return new Partial(sums, counts);
        }

        // Atribui cada ponto de [from, to) ao centróide mais próximo e acumula soma e contagem
        static void assignRange(List<DataPoint> dataset, double[][] centroids, int[] labels,
                                        int from, int to, double[][] sums, int[] counts){
            for (int i = from; i < to; i++){
                double[] x = dataset.get(i).getFeatures();
                int best = 0;
                double bestDistance = Double.MAX_VALUE;
                for (int c = 0; c < centroids.length; c++){
                    double distance = squaredDistance(x, centroids[c]);
                    if (distance < bestDistance){
                        bestDistance = distance;
                        best = c;
                    }
                }
                labels[i] = best;
                counts[best]++;
                for (int j = 0; j < x.length; j++){
                    sums[best][j] += x[j];
                }
            }
        }

        // Calcula a distância euclidiana ao quadrado
        static double squaredDistance(double[] a, double[] b){
            double sum = 0.0;
            for (int j = 0; j < a.length; j++){
                double diff = a[j] - b[j];
                sum += diff * diff;
            }
            return sum;
        }

    @Override
    public String getName(){
        return "kmeans";
    }

}