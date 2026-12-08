# Reproducibility

新接手的工作者請先讀 [CPU MPI 交接文件](MPI_HANDOFF.md)，確認分享檔案、版本與驗證範圍，再依下列指南操作。

原本 ABC 的建置與範例仍依 repository [README](../README.md)。本次獨立 CPU／MPI 實驗的安裝、編譯、驗證、單節點 suite、SLURM 與 hostfile 執行步驟見 [MPI_REPRODUCIBILITY.md](MPI_REPRODUCIBILITY.md)。

每批使用新的 run-id 保存資料，manifest 記錄實際 command、git commit、source SHA256、EPFL commit、CPU mask、warmup／repeat 與外部 launcher time。所有圖表由 raw data 經 collector／plot script 產生，未實測項目標示 Pending。
