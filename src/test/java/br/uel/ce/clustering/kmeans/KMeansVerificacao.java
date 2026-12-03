package br.uel.ce.clustering.kmeans;

import br.uel.ce.clustering.common.AlgorithmParams;
import br.uel.ce.clustering.common.ClusteringAlgorithm;
import br.uel.ce.clustering.common.DataPoint;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Imprime o hash dos rótulos dos três k-means em uma grade de casos. Rodando com o
 * código antigo e com o novo, as saídas devem ser idênticas.
 *
 * Uso: java -cp target/classes;target/test-classes br.uel.ce.clustering.kmeans.KMeansVerificacao
 */
public final class KMeansVerificacao {

    /** Blobs gaussianos com seed fixa. */
    static List<DataPoint> blobs(int n, int d, int centers, long seed) {
        Random random = new Random(seed);
        double[][] means = new double[centers][d];
        for (double[] mean : means) {
            for (int j = 0; j < d; j++) {
                mean[j] = random.nextDouble() * 20 - 10;
            }
        }
        List<DataPoint> points = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            double[] mean = means[random.nextInt(centers)];
            double[] x = new double[d];
            for (int j = 0; j < d; j++) {
                x[j] = mean[j] + 2 * random.nextGaussian();
            }
            points.add(new DataPoint(i, x));
        }
        return points;
    }

    static ClusteringAlgorithm[] algorithms() {
        return new ClusteringAlgorithm[]{new KMeansClassico(), new KMeansClustering(), new KMeansClusteringS()};
    }

    public static void main(String[] args) throws Exception {
        int[][] datasets = {{20_000, 2}, {3_000, 50}, {5, 2}, {1_001, 3}};
        for (int[] shape : datasets) {
            List<DataPoint> data = blobs(shape[0], shape[1], 6, 7);
            for (int k : new int[]{1, 5, 8}) {
                if (k > shape[0]) {
                    continue;
                }
                for (int maxIter : new int[]{1, 2, 5, 100}) {
                    for (int threads : new int[]{1, 2, 3, 4, 8, 16}) {
                        ExecutorService executor = Executors.newFixedThreadPool(threads);
                        for (ClusteringAlgorithm algorithm : algorithms()) {
                            AlgorithmParams params = AlgorithmParams.parse("k=" + k + ";maxIter=" + maxIter);
                            int[] labels = algorithm.run(data, params, executor, threads).getLabels();
                            System.out.printf("n=%d d=%d k=%d maxIter=%d threads=%d %s hash=%08x%n",
                                    shape[0], shape[1], k, maxIter, threads, algorithm.getName(), Arrays.hashCode(labels));
                        }
                        executor.shutdown();
                    }
                }
            }
        }
    }
}
