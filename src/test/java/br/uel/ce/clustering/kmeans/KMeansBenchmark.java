package br.uel.ce.clustering.kmeans;

import br.uel.ce.clustering.common.AlgorithmParams;
import br.uel.ce.clustering.common.ClusteringAlgorithm;
import br.uel.ce.clustering.common.DataPoint;

import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Mede os três k-means.
 *
 * Modo padrão (JVM aquecida): para cada dataset e número de threads, faz execuções de
 * aquecimento, depois alterna os algoritmos e imprime mediana, mínimo e máximo. "init" é
 * o tempo com maxIter=0 (só k-means++); "total" usa iterações fixas com tol=-1
 * (50 com d=2, 10 com d=50).
 *
 * Um caso só: "d k threads".
 *
 * Modo frio:"frio algoritmo threads" faz uma única execução com os parâmetros padrão,
 * como o Main.java, para medir o peso do aquecimento do JIT.
 */
public final class KMeansBenchmark {

    private static final int N = 150_000;
    private static final int ITERATIONS = 50;
    private static final int WARMUP = 5;
    private static final int REPETITIONS = 15;

    public static void main(String[] args) throws Exception {
        if (args.length > 0 && args[0].equals("frio")) {
            cold(args[1], Integer.parseInt(args[2]));
            return;
        }
        if (args.length == 3) { // um caso só: d k threads
            int d = Integer.parseInt(args[0]);
            int k = Integer.parseInt(args[1]);
            measure(KMeansVerificacao.blobs(N, d, k, 42), d, k, Integer.parseInt(args[2]));
            return;
        }
        for (int[] config : new int[][]{{2, 8}, {2, 5}, {50, 8}}) {
            int d = config[0];
            int k = config[1];
            List<DataPoint> data = KMeansVerificacao.blobs(N, d, k, 42);
            for (int threads : new int[]{1, 2, 4, 8}) {
                measure(data, d, k, threads);
            }
        }
    }

    private static void measure(List<DataPoint> data, int d, int k, int threads) throws Exception {
        ClusteringAlgorithm[] algorithms = KMeansVerificacao.algorithms();
        int iterations = d > 2 ? ITERATIONS / 5 : ITERATIONS; // com d=50 cada iteração é bem mais cara
        String[] phases = {"maxIter=0", "maxIter=" + iterations};
        double[][][] times = new double[algorithms.length][phases.length][REPETITIONS];
        ExecutorService executor = Executors.newFixedThreadPool(threads);

        for (int r = -WARMUP; r < REPETITIONS; r++) {
            for (int i = 0; i < algorithms.length; i++) {
                int a = Math.floorMod(r + i, algorithms.length); // a ordem muda a cada repetição
                for (int p = 0; p < phases.length; p++) {
                    double ms = time(algorithms[a], data, "k=" + k + ";tol=-1;" + phases[p], executor, threads);
                    if (r >= 0) {
                        times[a][p][r] = ms;
                    }
                }
            }
        }
        executor.shutdown();

        double baseline = median(times[0][1]);
        for (int a = 0; a < algorithms.length; a++) {
            double[] total = times[a][1];
            System.out.printf("d=%d k=%d threads=%d %-18s init=%7.1fms total=%7.1fms [%.1f-%.1f] speedup=%.2f%n",
                    d, k, threads, algorithms[a].getName(), median(times[a][0]), median(total),
                    total[0], total[REPETITIONS - 1], baseline / median(total));
        }
    }

    private static void cold(String name, int threads) throws Exception {
        List<DataPoint> data = KMeansVerificacao.blobs(N, 2, 8, 42);
        for (ClusteringAlgorithm algorithm : KMeansVerificacao.algorithms()) {
            if (algorithm.getName().equals(name)) {
                ExecutorService executor = Executors.newFixedThreadPool(threads);
                double first = time(algorithm, data, "k=8", executor, threads);
                double last = 0;
                for (int r = 0; r < 20; r++) {
                    last = time(algorithm, data, "k=8", executor, threads);
                }
                executor.shutdown();
                System.out.printf("%s threads=%d primeira=%.1fms aquecida=%.1fms%n", name, threads, first, last);
            }
        }
    }

    private static double time(ClusteringAlgorithm algorithm, List<DataPoint> data, String params,
                               ExecutorService executor, int threads) throws Exception {
        long start = System.nanoTime();
        algorithm.run(data, AlgorithmParams.parse(params), executor, threads);
        return (System.nanoTime() - start) / 1e6;
    }

    /** Ordena o vetor e devolve o elemento central. */
    private static double median(double[] values) {
        Arrays.sort(values);
        return values[values.length / 2];
    }
}
