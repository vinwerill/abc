# CPU 瓶頸優化與修改前後對照（2026-12-11）

**版本註記：本文件保留v1試作紀錄。v1 Broad完整完成；Focus因C槽空間不足中斷，含失敗／不完整檔案，不可視為完整通過。最終v2將底層改動限制在adaptive模式，fixed回到原有執行路徑，見[正式優化紀錄](MPI_CPU_OPTIMIZATION.md)。**

本次依據 [瓶頸實驗](MPI_BOTTLENECK_STUDY.md)，嘗試減少小工作量的同步成本與大工作集的退化。比較的是修改前的真實執行檔、新版fixed與新版adaptive，不用前一批不同時段的時間直接計算本次改善倍率。ABC原版模擬程式碼保持原樣。

## 實際修改

可檢視完整 [core_changes.patch](../results/optimization/cpu-opt-v1-20261211-analysis/core_changes.patch)。這是本次開始時保存的三個核心檔案，與修改後的逐行diff；各批另有before／after source snapshots、binary SHA256與編譯provenance。

| 檔案／函式 | 修改內容 | 用意 |
|---|---|---|
| `include/mpi/cpu_backend.hpp`：`Pool::evaluate_avx<G>()`、`tile()` | SIMD groups的dispatch改成每tile一次；在具AVX2 target的函式內迴圈處理所有gates | 讓編譯器可inline AVX kernel，減少每gate間接函式呼叫 |
| 同檔：`Pool`建構／解構、`run()`、`entry()` | 呼叫端擔任worker0；只建立threads−1個背景workers；呼叫端直接執行工作後才等候其餘workers | 減少呼叫端只等待的成本，總計算worker數仍不超過配置 |
| 同檔：`execute()` | tile索引的atomic fetch_add使用relaxed ordering | 索引只負責領取互斥工作範圍；run資料發布與完成仍由mutex／condition variables同步 |
| 同檔：`Config`、`options()`、`run()` | 新增 `--cpu-policy fixed|adaptive`，預設fixed；adaptive把使用者tile／threads當上限 | 保留可明確控制的固定設定，同時提供小工作量與工作集保護策略 |
| `benchmarks/compare_worker.cpp` | 記錄policy、effective tile／workers，更新intermediate plan估計 | 將請求設定、選定設定與實際忙碌workers分開觀察 |
| `src/mpi/mpi_main.cpp` | 每rank記錄policy與effective設定 | 同一CPU Pool可在MPI／Hybrid使用；MPI分配／通訊演算法本次未改寫 |
| `compare_with_abc.py`、`compare_abc.ps1` | 接受並轉交新policy選項 | 既有選電路工具可以直接測新版策略 |

背景workers即使不被指派計算，也必須完成該generation的acknowledgement，才允許下一次重用run狀態。單worker快速路徑不廣播；上一個parallel run已等候全部背景ack，避免大小交替執行時，延遲喚醒的worker錯用下一批buffers。

## Adaptive策略的實際規則

1. 以2 MiB／worker作為intermediate working-set目標，選擇不超過使用者tile上限的2次方tile；向量化目標下限為4 words，若使用者原本指定小於4仍尊重該上限。
2. 以8 MiB作為合計intermediate working-set目標，限制啟用worker數。
3. 每個worker至少希望有131072個`gate × word`的估計工作量；不足時減少workers，最低1個。
4. workers不得超過tile任務數，也不得超過使用者threads上限。

這些是保守啟發式常數，**不是量測出的實體cache大小，也不是記憶體硬上限**。若電路很大，單一4-word tile仍可能超出目標；實際記憶體限制仍由既有preflight檢查負責。估算只涵蓋intermediate values，不含inputs、outputs、graph、reference、thread stacks等。recycling保留的capacity也可能大於這次run的plan。

`fixed`保留請求tile與worker數，仍使用新版kernel／Pool。`adaptive`會調整實際tile與workers；原始JSONL的`effective_tile_words`／`effective_workers`記錄選定設定，`actual_busy_threads`則是實際取得tile的數量。MPI的effective設定在各rank記錄中；requested MPI tiles與CPU內部tiles是不同層次。

## 對照實驗方法

- Broad：13個電路（前一輪10個，加上i10、i2c、multiplier）；4096／65536 patterns，threads8、tile8／64、G4、seed42，warmup5、repeat15。
- Focus：router、log2、multiplier；4096／65536 patterns，threads1／4／8、tile8／64、固定G1、seeds42／43／44，warmup5、repeat15。
- 每個設定比較frozen before、after-fixed、after-adaptive三種variants，以固定亂數打亂執行順序，各process依序執行於相同CPU集合。
- 電路沿用已驗證轉換的normalized AIG，記錄來源manifest／AIG hashes；同case共用實際input bytes及ABC原版reference。
- 每次repeat完整逐word驗證輸出；最終檔案另外做完整binary與graph metadata比對。
- request涵蓋預載入inputs到outputs／tail mask完成，不含讀檔、parse、setup、verification與startup。RSS包含process lifetime setup／reference／verification。
- 不把AB process內的15個repeats視為15次獨立系統實驗；focus圖呈現三個seed中位數的範圍。10%快慢門檻只是描述性分類，不是顯著性檢定。

結果目錄：

- [Broad summary](../results/optimization/cpu-opt-v1-20261211-broad/summary.csv)
- [Focus summary](../results/optimization/cpu-opt-v1-20261211-focus/summary.csv)
- [完整比較、退化設定與圖表](../results/optimization/cpu-opt-v1-20261211-analysis/REPORT.md)
- [正確性測試紀錄](../results/optimization/cpu-opt-v1-20261211-analysis/validation.json)

## 正確性與同步測試

`benchmarks/test_cpu_policy.cpp`在同一Pool反覆交替大小工作量，涵蓋fixed／adaptive、static／dynamic、G1／2／4／8、recycling on／off，核對獨立公式輸出與tile處理次數。以AddressSanitizer及UndefinedBehaviorSanitizer執行672次runs通過；這不是ThreadSanitizer的race-free證明。

`benchmarks/test_abc_comparison.py --cpu-policy fixed`及`--cpu-policy adaptive`各108組原版differential configurations通過，另確認破壞reference可定位錯誤、weighted／dynamic／guided MPI、zero-work ranks、recycling off及拒絕sequential電路。這是已測輸入的一致性驗證，不是所有可能輸入的形式化證明。

## 使用與重現

既有PowerShell入口：

```powershell
.\scripts\compare_abc.ps1 -Circuit epfl:log2,epfl:router `
  -Patterns 4096,65536 -Threads 8 -TileWords 64 `
  -CpuPolicy adaptive -RunId adaptive-my-new-run
```

WSL／Linux：

```bash
bash scripts/build_compare.sh --with-mpi
python3 benchmarks/test_abc_comparison.py --cpu-policy fixed
python3 benchmarks/test_abc_comparison.py --cpu-policy adaptive
python3 benchmarks/compare_with_abc.py --no-build \
  --circuit epfl:log2 epfl:router --patterns 4096 65536 \
  --threads 8 --tile-words 64 --cpu-policy adaptive --run-id adaptive-new-run
```

本機已保存修改前worker與source／build hashes於`build/optimization/before/`。使用新的prefix重現前後比較：

```bash
bash scripts/run_cpu_optimization.sh cpu-opt-my-new-run
```

腳本要求已建置新版worker及已保存的舊worker；`compare_cpu_optimization.py`檢查新binary對應compiled provenance及舊binary的frozen hash。before／after執行檔、inputs與output matrices均被gitignore；分享repository時不會上傳編譯產物。各run的source snapshots、編譯provenance、manifest與原始JSONL／CSV仍可用來審查。重新clone後需另外重建對應before版本，不能拿新版改名當baseline。

本次是單節點WSL實驗；無硬體perf counters，不宣稱已確認cache-miss率、DRAM頻寬或多節點收益。adaptive仍為明確啟用的選項，不能把本批搜尋結果當成所有電路都最佳。
