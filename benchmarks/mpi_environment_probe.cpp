// Environment smoke test only; this is not an AIG performance benchmark.
#include <mpi.h>
#include <pthread.h>
#include <sched.h>
#include <sys/resource.h>
#include <unistd.h>
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <immintrin.h>
#include <vector>

__attribute__((target("avx2"))) static bool check_avx2() {
    alignas(32) uint64_t a[4] = {0, 1, UINT64_MAX, UINT64_C(0x12345678)};
    alignas(32) uint64_t b[4] = {1, 0, 42, UINT64_C(0x87654321)};
    alignas(32) uint64_t result[4];
    auto av = _mm256_load_si256(reinterpret_cast<const __m256i*>(a));
    auto bv = _mm256_load_si256(reinterpret_cast<const __m256i*>(b));
    _mm256_store_si256(reinterpret_cast<__m256i*>(result), _mm256_andnot_si256(bv, av));
    for (int i = 0; i < 4; ++i)
        if (result[i] != (a[i] & ~b[i])) return false;
    return true;
}

struct Work {
    std::vector<uint64_t> a, b, output;
};
static void* compute(void* argument) {
    auto& work = *static_cast<Work*>(argument);
    for (size_t i = 0; i < work.a.size(); ++i)
        work.output[i] = work.a[i] & ~work.b[i];
    return nullptr;
}
int main(int argc, char** argv) {
    int provided = 0;
    MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);
    int valid = provided >= MPI_THREAD_FUNNELED;
    const bool avx2 = __builtin_cpu_supports("avx2") && check_avx2();
    valid &= avx2;
    // Two words for 65 actual patterns: exercises tail masking and zero work
    // when four ranks are launched. Partition avoids nWords * rank overflow.
    const int words = 2;
    std::vector<int> counts(size), offsets(size);
    for (int r = 0; r < size; ++r) {
        counts[r] = words / size + (r < words % size);
        offsets[r] = r ? offsets[r - 1] + counts[r - 1] : 0;
    }
    std::vector<uint64_t> a{UINT64_C(0xf00ff00ff00ff00f), 1};
    std::vector<uint64_t> b{UINT64_C(0x0123456789abcdef), 0};
    Work work;
    work.a.resize(counts[rank]);
    work.b.resize(counts[rank]);
    work.output.resize(counts[rank]);
    int patterns = rank == 0 ? 65 : 0;
    MPI_Bcast(&patterns, 1, MPI_INT, 0, MPI_COMM_WORLD);
    valid &= patterns == 65;
    MPI_Barrier(MPI_COMM_WORLD);
    double start = MPI_Wtime();
    MPI_Scatterv(a.data(), counts.data(), offsets.data(), MPI_UINT64_T,
                 work.a.data(), counts[rank], MPI_UINT64_T, 0, MPI_COMM_WORLD);
    MPI_Scatterv(b.data(), counts.data(), offsets.data(), MPI_UINT64_T,
                 work.b.data(), counts[rank], MPI_UINT64_T, 0, MPI_COMM_WORLD);
    pthread_t thread;
    const int created = pthread_create(&thread, nullptr, compute, &work);
    if (created) MPI_Abort(MPI_COMM_WORLD, created);
    pthread_join(thread, nullptr);
    std::vector<uint64_t> output(words);
    MPI_Gatherv(work.output.data(), counts[rank], MPI_UINT64_T,
                output.data(), counts.data(), offsets.data(), MPI_UINT64_T,
                0, MPI_COMM_WORLD);
    double elapsed = MPI_Wtime() - start, maximum = 0;
    MPI_Reduce(&elapsed, &maximum, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
    if (!rank) {
        output.back() &= 1;
        // Independent one-pattern-at-a-time scalar oracle, all 65 patterns.
        for (int p = 0; p < patterns; ++p) {
            int expected = ((a[p / 64] >> (p % 64)) & 1)
                         & !((b[p / 64] >> (p % 64)) & 1);
            valid &= int((output[p / 64] >> (p % 64)) & 1) == expected;
        }
    }
    int all_valid = 0;
    MPI_Allreduce(&valid, &all_valid, 1, MPI_INT, MPI_MIN, MPI_COMM_WORLD);
    char host[MPI_MAX_PROCESSOR_NAME];
    int host_length;
    MPI_Get_processor_name(host, &host_length);
    cpu_set_t affinity;
    CPU_ZERO(&affinity);
    sched_getaffinity(0, sizeof affinity, &affinity);
    struct rusage usage;
    getrusage(RUSAGE_SELF, &usage);
    // Print in rank order, outside the timed region.
    for (int r = 0; r < size; ++r) {
        MPI_Barrier(MPI_COMM_WORLD);
        if (r == rank) {
            std::cout << "rank=" << rank << " host=" << host
                      << " words=" << counts[rank]
                      << " thread_support=" << provided
                      << " avx2=" << (avx2 ? "PASS" : "FAIL")
                      << " peak_rss_kib=" << usage.ru_maxrss << " affinity=";
            for (int c = 0; c < CPU_SETSIZE; ++c)
                if (CPU_ISSET(c, &affinity)) std::cout << c << ':';
            std::cout << std::endl;
        }
    }
    if (!rank)
        std::cout << "MPI_PTHREAD_COLLECTIVES_65_PATTERNS="
                  << (all_valid ? "PASS" : "FAIL")
                  << " ranks=" << size << " elapsed_max_ms=" << maximum * 1000
                  << std::endl;
    MPI_Finalize();
    return all_valid ? 0 : 1;
}
