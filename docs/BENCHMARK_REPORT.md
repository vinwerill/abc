# Benchmark Report

本次 CPU／MPI 單節點實測報告：[MPI_BENCHMARK_REPORT.md](MPI_BENCHMARK_REPORT.md)。

保留每批 raw timing／memory／rank／thread／communication／correctness／hardware CSV，並將 summaries、PNG／SVG figures 與 logs 分開保存。Single-node rank scaling 與真實 multi-node scaling 明確分列，沒有以多 process 冒充多節點。

尚未執行的 multi-node、big／little／mixed、NUMA remote access 等限制與原因，見 [MPI_ENVIRONMENT_CHECK.md](MPI_ENVIRONMENT_CHECK.md)。
