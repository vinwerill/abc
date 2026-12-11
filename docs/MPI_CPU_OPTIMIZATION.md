# CPU 優化：最終v2與修改前後實驗

後續已新增 [Router／log2自動校準與門檻控制實驗](MPI_CPU_AUTOTUNE.md)，包含同Pool快取、首次成本、實際1000次請求與門檻調整。以下保留原adaptive-v2版本紀錄，新功能與新數據以後續文件為準。

> 清理註記：歷史實驗資料與編譯暫存已清除，舊`results/`連結已失效，以下數值保留為歷史文字結論。實際原始碼差異已另存於 [修改diff](MPI_CPU_OPTIMIZATION_DIFF.md)；重跑須建置程式並準備before版本。新產生的測試資料與編譯產物受gitignore排除，不會上傳。

本次針對小工作量的thread成本，以及大tile造成的工作集／擴展性退化，新增明確啟用的`adaptive` CPU策略。預設`fixed`保留原有kernel呼叫、全部背景workers及呼叫端等待的執行路徑；沒有把不穩定的底層修改直接套用到所有設定。

## 修改內容與版本

第一版曾把caller participation與AVX外層dispatch也套用於fixed。13電路、52個成對設定的v1 Broad中，after-fixed有14個快超過10%、9個慢超過10%；adaptive則41個快超過10%、沒有慢超過10%的設定。10%只是描述門檻，不是統計顯著性判定。因此最終v2把底層改動與adaptive綁定，fixed採原有路徑。[v1紀錄](MPI_CPU_OPTIMIZATION_V1.md)。

v1 Focus因C槽空間不足中斷，已標記`RUN_INTERRUPTED.json`，不作完整通過的結果使用。寫入失敗曾使CPU header變成空檔，已從v1完整source snapshot還原，再套用v2修正、重新建置及測試。已完成的v1 Broad raw CSV／JSONL與snapshots保留；清除的是可重建的矩陣。新版比較工具在開始每個case前檢查空間，每個variant完整比對成功後移除重建性矩陣，保留hashes與量測紀錄。

最終實際差異：[core_changes.patch](../results/optimization/cpu-opt-v2-20261211-analysis/core_changes.patch)。

| 檔案／函式 | 最終修改 |
|---|---|
| `include/mpi/cpu_backend.hpp`：`Config`／`options()` | 增加 `--cpu-policy fixed|adaptive`；預設fixed |
| `Pool::run()` | adaptive選擇effective tile與workers，使用者設定作上限；選為1 worker時直接在呼叫端執行，不廣播 |
| `Pool`建構／解構、`entry()`、`run()` | 僅adaptive由呼叫端擔任worker0，背景threads減1；等待所有背景ack才重用run狀態，包含未指派工作的workers |
| `Pool::evaluate_avx<G>()`、`tile()` | 僅adaptive將AVX groups的dispatch移至每tile，讓per-gate kernel可以inline |
| `Pool::execute()` | static排程按effective workers分配；保留原有atomic領取索引的同步語意 |
| `benchmarks/compare_worker.cpp` | 記錄requested／effective／busy workers，按plan估計intermediate bytes |
| `src/mpi/mpi_main.cpp` | 每rank記錄policy及effective設定，CPU策略可供Hybrid使用；MPI分配／通訊演算法未改寫 |
| `compare_with_abc.py`、`compare_abc.ps1` | 接受新policy並轉交；CSV新增effective欄位，MPI詳情見rank stats |
| `compare_cpu_optimization.py` | frozen before與新fixed／adaptive在相同cpuset和input bytes對照，打亂variant順序，完整驗證原版輸出，記錄所有成功／失敗設定 |
| `analyze_cpu_optimization.py` | 完整成對表、快慢分布、三seed圖表，以及相對「修改前人工調參最佳值」的比較 |

ABC原有`giaSimBase.c`／`giaSim.c`未修改。最終來源與binary hashes在各run的manifest、before／after編譯provenance與source snapshots。

## Adaptive規則

- Intermediate values目標：2 MiB／worker、合計8 MiB；tile取不超過requested上限的2次方，向量化目標最小4 words，若requested更小則尊重requested。
- 以`gate_count × local_words`估計工作量，每個worker希望至少有131072 gate-words；不足時縮減workers，最低1。
- Workers不得超過requested threads、工作集目標允許數量或tile任務數。
- 這是啟發式目標，並非實體cache量測或記憶體硬上限；極大電路的單tile可能超出目標。Inputs／outputs／graph／reference／stacks不包含在8 MiB內。
- `effective_workers`是選定的上限，`actual_busy_threads`才是實際取得tiles的workers；保留的buffer capacity也可能大於這次plan。
- Adaptive縮小tile後，可能只執行4-word AVX迴圈而無法進入完整`4×groups`展開區塊；CPU的`group_block_eligible`按effective tile計算，requested欄位另存。MPI各rank設定不同時應檢查rank telemetry，不能只按requested groups解讀。

自動策略主要避免明顯不合適的設定。與「原本threads8、tile64」相比的大幅加速，不能解讀為每gate指令速度提升同樣倍數；應同時看報告中相對修改前人工調參最佳值的表格。

## 實驗與驗證

正式v2實驗：

- Broad：13電路（adder、div、log2、sqrt、mem_ctrl、router、arbiter、c6288、sha256、aes、i10、i2c、multiplier）；4096／65536 patterns；threads8、tile8／64、G4、seed42；warmup5、repeat15。
- Focus：router、log2、multiplier；同兩種patterns；threads1／4／8、tile8／64、G1、seeds42／43／44；warmup5、repeat15。
- 三種variants：本次修改前保存的真實binary、最終fixed、最終adaptive。各process依序跑於相同cpuset；每case共用input matrix及ABC原版reference。
- Request不含讀檔、解析、setup、verification與process startup；每repeat均完整逐word驗證，另以最終output file與graph metadata逐bytes核對。檔案刪除發生在比對完成後。
- 三seed圖表先取每個seed的15次中位數，再取中位數及min／max範圍，不把同process的15次視為15次獨立系統實驗。

資料與結果：

- [正式Broad CSV](../results/optimization/cpu-opt-v2-20261211-broad/summary.csv)
- [正式Focus CSV](../results/optimization/cpu-opt-v2-20261211-focus/summary.csv)
- [完整前後比較、退化設定與圖表](../results/optimization/cpu-opt-v2-20261211-analysis/REPORT.md)
- [測試紀錄與來源](../results/optimization/cpu-opt-v2-20261211-analysis/validation.json)

正式兩批共480組variant configurations、7200次CPU量測全部PASS；另有44個case的ABC原版reference invocations，每個15次measured repeats（660次），保留於各case的`abc.jsonl`，不混入7200的CPU樣本數。MPI／Hybrid相容性另跑12組設定、36次量測，全數PASS，見 [validation run](../results/compare/cpu-opt-v2-hybrid-validation-20261211/REPORT.md)。

下表採focus的3個seed中位數，各seed先取15次中位數。比較對象是本次修改前的CPU binary，同一requested設定，G1；adaptive實際設定列於表中。

| 電路／patterns | Requested threads／tile | Before ms | Adaptive ms | 倍率 | Adaptive workers／tile |
|---|---|---:|---:|---:|---|
| router／4096 | 8／8 | 0.18788 | 0.01264 | 14.87× | 1／8 |
| log2／65536 | 8／64 | 24.82600 | 3.32249 | 7.47× | 4／8 |
| multiplier／65536 | 8／64 | 20.65697 | 2.59519 | 7.96× | 4／8 |

log2該case的process peak RSS中位數約148.96→29.39 MiB，包含setup／verification，不是純kernel記憶體。以13電路Broad中的52個成對設定看，adaptive有43個快超過10%、0個慢超過10%；focus的108個成對設定有76個快超過10%、1個慢超過10%。退化case是log2／65536、seed44、requested4 threads／T8，約0.861×（耗時增加約16%）；仍保留於完整表格。

這些大倍率主要來自自動避開錯誤配置。相對修改前已人工調好的最佳抽樣設定，log2大輸入約1.03×、multiplier大輸入約1.06×，不能當成顯著kernel收益。router／65536若使用adaptive上限8 threads／T64，約0.236 ms，仍慢於修改前人工選1 thread／T64的約0.136 ms；因此目前策略尚不能取代完整調參。單執行緒／低延遲需求可繼續明確指定threads1。

`test_cpu_policy.cpp`在同一Pool交替大小，獨立公式驗證輸出與tile次數，涵蓋兩種policy、static／dynamic、G1／2／4／8、recycling on／off。最終v2的ASan／UBSan及ThreadSanitizer各672次runs通過，TSan未偵測到race；這仍不是所有排程的形式化證明。原版differential測試另涵蓋tail bits、常數／反相、corrupted reference、weighted／dynamic／guided MPI、zero work及recycling off。

## 使用

```powershell
.\scripts\compare_abc.ps1 -Circuit epfl:log2,epfl:router `
  -Patterns 4096,65536 -Threads 8 -TileWords 8,64 `
  -CpuPolicy adaptive -RunId adaptive-my-new-run
```

不加`-CpuPolicy adaptive`就是fixed。Linux／WSL也可在CPU或MPI executable加入`--cpu-policy adaptive`。先用較小tile（例如8）能避免小電路選到雖符合工作集目標、卻非最快的較大tile；adaptive沒有宣稱取代完整調參。

重建與重現（每次使用新run ID／prefix）：

```bash
bash scripts/build_compare.sh --with-mpi
python3 benchmarks/test_abc_comparison.py --cpu-policy fixed
python3 benchmarks/test_abc_comparison.py --cpu-policy adaptive
bash scripts/run_cpu_optimization.sh cpu-opt-my-new-run
```

對照腳本要求已保存的`build/optimization/before/compare_worker`及其manifest；可用第二個參數指定另一個frozen before路徑。它核對舊binary hash、新compiled provenance。Before／after binaries與矩陣被gitignore；source snapshots、原始JSONL／CSV、manifest及編譯紀錄保留。重新clone後須重建真正的before版本，不能把新版改名當baseline。

本次是單節點WSL，無可用硬體perf cache counters，沒有多節點或DRAM bandwidth飽和的量測結論。短case存在頻率／排程波動；仍需在目標實機與更多電路驗證。所有改善結論以實測範圍為限，完整表格保留變慢的設定。
