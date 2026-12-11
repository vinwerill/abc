# Router／log2：門檻調整、自動校準與成本攤提實驗

> 清理註記：本批CSV／JSONL、圖表、矩陣、source snapshots與編譯暫存已依要求刪除，下方`results/`連結目前是歷史路徑。文字結論、實驗／分析腳本及[核心實際diff](MPI_CPU_AUTOTUNE_DIFF.md)保留。重跑前先建置程式，再使用全新的run ID。

## 結論與建議

- **router，4096 patterns**：已知工作負載直接選1 thread、tile8／16即可；自動校準能選出相近設定，但約需9 ms啟動成本，單次請求不划算。
- **router，65536 patterns**：提高adaptive的工作量門檻，比啟動校準更便宜。第二階段128K→256K使workers由2→1，三seed中位數0.24531→0.13404 ms，約1.83×，沒有校準成本。
- **router，約百萬patterns**：仍值得使用多workers。提高門檻至256K仍選8 workers／tile64；autotune沒有穩定超越既有adaptive。
- **log2，大輸入**：保留既有工作集限制，4 workers／tile8已是很好的起點。65536 patterns的autotune穩態沒有明顯改善，校準約0.74～0.80秒；實測1000次仍未攤平。
- **log2，4096 patterns**：第一階段校準均選4 workers／tile4，0.84973→0.62853 ms，但校準約77 ms。已知工作量可直接測固定4 threads／tile4，省去搜尋。

新功能均明確啟用；預設仍是`fixed`，adaptive門檻預設仍128K，沒有將256K當成所有電路的通用最佳值。校準會受系統狀態影響，不能保證勝過離線調參或既有adaptive。

## 實際新增的功能

| 檔案／函式 | 修改 |
|---|---|
| `cpu_backend.hpp`：`Config`／`options()` | 新增`autotune` policy、`--cpu-tune-repeats`、`--cpu-min-gate-words` |
| `Pool::heuristic()` | 抽出既有adaptive規則，將原128K工作門檻改為可調參數；預設不變 |
| `Pool::run_plan()` | 執行指定的worker／tile組合，沿用既有caller participation與背景ack同步 |
| `Pool::tune()` | 小型候選搜尋、warmup／pilot、打亂測量順序、逐候選核對完整輸出、選定plan後釋放校準buffer |
| `Pool::run()` | 同一Pool按local word count快取plan，最多8項、FIFO淘汰；命中時直接執行，不重新搜尋 |
| `compare_worker.cpp` | 記錄首次完整request、校準總時間、calls／hits、候選分數與選定設定 |
| `mpi_main.cpp` | 各rank記錄門檻、校準累計時間與命中次數；沒有修改MPI通訊演算法 |
| `compare_with_abc.py`／`compare_abc.ps1` | 開放新參數與對應CSV欄位 |
| 新增的實驗／分析腳本 | 固定網格、adaptive／autotune、實際1000次重用、門檻控制實驗及PNG／SVG |

校準候選為workers1／2／4／requested max，以及tile4／8／16／requested max，加上原adaptive plan；尊重使用者上限並依任務數縮減，重複組合合併。多worker候選intermediate working set限制32 MiB，單worker保留安全fallback。此預算不是硬體cache量測，亦不含inputs／outputs／reference等記憶體。

每個候選先暖身及pilot，估計約0.2 ms的批次（最多64次），預設測3輪，各輪順序打亂，取中位數。若分數在最佳值5%內，優先較少workers，再較小tile。候選的完整輸出與單worker參考比對，真正measured requests另與ABC原版逐word核對。

快取只存設定，不存輸出。不同輸入內容仍會重新計算；key是local words，電路、參數與CPU配置由Pool生命週期固定。快取**不跨程序保存**；重新建立Pool／重啟程序會重校準，負載與CPU頻率變化不會自動觸發重校準。

## 第一階段：完整網格與冷／熱請求

結果：[報告與圖表](../results/autotune/router-log2-autotune-v1-20261211/REPORT.md)、[summary](../results/autotune/router-log2-autotune-v1-20261211/summary.csv)、[實際回本點](../results/autotune/router-log2-autotune-v1-20261211/observed_break_even.csv)。

Router測4096／65536／1048576 patterns；log2測4096／65536／131072。各有seeds42／43／44，G1，固定網格threads1／2／4／8 × tile4／8／16／64；另測max8／tile64的adaptive與autotune。固定／adaptive暖身5次、測15次；autotune量一次含校準的首次request，再測15次cache hits。

共324組設定、4878個CPU樣本，另外兩電路在65536 patterns各跑3 seeds × 2 policies × 1000次真實連續請求，共12000個CPU樣本。每個repeat完整比對新產生的ABC原版packed reference，最終output／graph metadata也逐bytes核對，全部PASS。離線網格最佳值不含掃描成本，只作人工調參參考。

三seed的「每seed repeats中位數」再取中位數：

| 電路 | Patterns | Adaptive ms | Autotune cached ms | 校準 ms |
|---|---:|---:|---:|---:|
| router | 4096 | 0.01976 | 0.01268 | 9.17 |
| router | 65536 | 0.22866 | 0.13752 | 14.78 |
| router | 1048576 | 0.83490 | 0.87824 | 131.77 |
| log2 | 4096 | 0.84973 | 0.62853 | 77.09 |
| log2 | 65536 | 3.11934 | 3.27068 | 741.31 |
| log2 | 131072 | 5.56057 | 5.68455 | 1602.47 |

### 實際連續1000次，包含首次校準

| 電路／65536 patterns | Adaptive request總和 ms | Autotune request總和 ms | 結果 |
|---|---:|---:|---|
| router | 273.703 | 158.993 | 約1.72×；三個seed於第122／122／147次後，在已測序列中持續回本 |
| log2 | 3281.815 | 3813.834 | 約慢16%；三個seed在1000次內皆未持續回本 |

總和為每個request的實測interval相加，不含兩次request間的JSONL寫入／外部reference驗證。它不是完整process wall time。回本點是已測序列中最後一次累計耗時較慢後的下一個請求數，不保證未來系統狀態下相同。報告另外提供用首次成本及穩態時間推算的模型，圖中以線表示模型、叉號表示實測。

## 第二階段：提高平行化工作門檻

結果：[同批比較報告](../results/autotune/router-log2-threshold-v2-20261211/REPORT.md)、[每seed數據](../results/autotune/router-log2-threshold-v2-20261211/summary.csv)。

以相同電路、input bytes與reference hashes，比較128K／256K／512K gate-words門檻、autotune，以及第一階段選出的固定設定。共90組設定、1368個CPU樣本，全部與新產生的ABC原版輸出及metadata一致。各階段binary／source hashes均保存；第二階段新增門檻參數，並把校準計時擴至函式返回、資源清理與cache insertion。首次request兩階段皆量完整API，跨階段數字不作直接因果比較。

| 電路 | Patterns | Adaptive128K ms | Adaptive256K ms | Adaptive512K ms |
|---|---:|---:|---:|---:|
| router | 4096 | 0.01695 | 0.02367 | 0.01792 |
| router | 65536 | 0.24531 | 0.13404 | 0.14156 |
| router | 1048576 | 0.83805 | 0.84874 | 0.81922 |
| log2 | 4096 | 0.87514 | 0.83280 | 0.75055 |
| log2 | 65536 | 2.98880 | 3.22030 | 3.05771 |
| log2 | 131072 | 5.50204 | 5.65285 | 6.47163 |

門檻單位是`gate_count × local_words`，其中一word代表64個patterns，不是patterns數。Router的65536 patterns約`257 × 1024 = 263168` gate-words：128K允許2 workers，256K只允許1。這解釋了該case的結構性改善。

相同選定plan仍有時間差：例如router／4096各門檻皆1 worker／T64，log2大輸入皆4／T8；不能把這些差異直接說成門檻改變的收益或退化。系統頻率、排程與微小request的量測波動仍明顯，應看實際選定設定、每seed範圍與完整表格。較高門檻也不是越高越好。

## 操作與重現

Router中等工作量的低成本設定：

```powershell
.\scripts\compare_abc.ps1 -Circuit epfl:router -Patterns 65536 `
  -Threads 8 -TileWords 64 -Groups 1 -CpuPolicy adaptive `
  -CpuMinGateWords 262144 -NoBuild -RunId router-threshold-new
```

未知工作負載、預計長時間重用同一Pool時，可測校準：

```powershell
.\scripts\compare_abc.ps1 -Circuit epfl:router,epfl:log2 `
  -Patterns 4096,65536 -Threads 8 -TileWords 64 -Groups 1 `
  -CpuPolicy autotune -CpuTuneRepeats 3 -NoBuild -RunId autotune-new
```

`-NoBuild`要求目前binary的compiled provenance吻合；修改程式後先建置。一般benchmark的warmup可能先完成校準，需看`first_request_ms`及`cpu_tuning_total_ms`，不能只看穩態request就宣稱冷啟動更快。

Linux／WSL完整實驗：

```bash
bash scripts/build_compare.sh --with-mpi
python3 benchmarks/run_autotune_experiment.py --run-id autotune-new
python3 benchmarks/run_cpu_threshold_experiment.py \
  --source-run results/autotune/autotune-new --run-id thresholds-new
```

第一個腳本預設也跑1000次連續請求；快速試跑可用`--seeds 42 --repeat 5 --long-run-requests 0`。第二個腳本使用第一批的輸入／reference hashes與離線固定設定，必須先有該批資料。每個run ID須全新；矩陣在完整比對後刪除以控制磁碟用量，CSV／JSONL／manifest／source snapshots／編譯provenance保留，且由gitignore排除。

## 正確性與限制

- 兩階段合計18246個正式CPU樣本（4878＋12000＋1368），全數與ABC原版一致；ABC reference樣本另有78個，不混入CPU樣本數。
- `test_abc_comparison.py --cpu-policy autotune`的108組原版differential configurations通過，含scalar／packed／SIMD／pthread／MPI、tail、反相／常數、corrupted reference及sequential拒絕。
- `test_mpi_file_io.py`新增autotune，72組MPI／Hybrid設定、144次repeats及故意破壞reference測試通過。
- ASan／UBSan與TSan各通過1008次交替大小與不同輸入的Pool runs；最終版本另測門檻控制、8項FIFO淘汰與cache hit後輸入改變，均通過。[驗證彙整與來源hash](../results/autotune/router-log2-threshold-v2-20261211/validation.json)。
- 這是單節點WSL實驗，未收集硬體cache-miss／DRAM bandwidth；沒有多節點加速結論。
- 快取不跨process，也不會隨CPU頻率／背景負載改變而自動失效；單次工作與已知好設定通常適合直接fixed／adaptive。
- 此搜尋是小型候選網格，分數有雜訊；不宣稱全域最佳或所有電路都能受益。所有變慢的case也保留於報告。
