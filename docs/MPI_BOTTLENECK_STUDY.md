# 多電路瓶頸實驗（2026-12-11）

本實驗新增 10 個電路，先廣泛篩選，再對 `epfl:log2` 和 `epfl:router` 做控制變因追測。沒有修改模擬核心，新增的是實驗與分析腳本。

## 實驗設計與產物

| 階段 | 設定 | 結果目錄 |
|---|---|---|
| 篩選 | 10 電路；4096／65536 patterns；tile 8／64；G4；單執行緒 packed／SIMD、pthread8、MPI8×1、Hybrid2×4；seed42；warmup3、repeat10 | [screen](../results/compare/bottleneck-screen-20261211/REPORT.md) |
| log2 追測 | 65536 patterns；threads1／2／4／8；tile4／8／16／32／64／128；固定G1；seed42／43／44；warmup5、repeat15 | [log2](../results/compare/bottleneck-20261211-focus-log2/REPORT.md) |
| router 追測 | 4096／65536／1048576 patterns；threads1／2／4／8；MPI ranks1／2／4／8；tile8／64；固定G1；3 seeds；warmup5、repeat15 | [router](../results/compare/bottleneck-20261211-focus-router/REPORT.md) |

完整跨批彙整與圖表：[MEASURED.md](../results/compare/bottleneck-20261211-analysis/MEASURED.md)。各批 manifest 記錄來源、二進位與輸入 hashes、完整命令、硬體、CPU affinity；raw timings 不改寫。以下追測數字採「每個 seed 的 repeats 中位數，再取三個 seed 中位數」；圖上的誤差棒是 seed 中位數的 min／max，並非信賴區間。

三批合計448組設定、5620次measured repeats，均為PASS，沒有跳過或失敗設定。分析目錄另存input CSV hashes、分析腳本與重現腳本快照。

## 第一輪：多種電路都有改善，但小工作量不適合多 worker

下表為 65536 patterns 的篩選結果，基準是同一批的 ABC packed 原版。這是已搜尋設定中的最佳值，不是所有設定的全域最佳值。

| 電路 | Nodes | 原版 ms | 本次最快 | 最快 ms | 加速比 |
|---|---:|---:|---|---:|---:|
| EPFL adder | 1406 | 2.071 | pthread8 T8 | 0.477 | 4.34× |
| EPFL div | 57504 | 247.380 | Hybrid2×4 T8 | 20.329 | 12.17× |
| EPFL log2 | 32125 | 134.407 | pthread8 T8 | 5.081 | 26.45× |
| EPFL sqrt | 24811 | 96.933 | pthread8 T8 | 3.201 | 30.28× |
| EPFL mem_ctrl | 49272 | 176.878 | pthread8 T8 | 21.750 | 8.13× |
| EPFL router | 348 | 0.383 | 單執行緒 SIMD T64 | 0.139 | 2.76× |
| EPFL arbiter | 12225 | 44.911 | pthread8 T8 | 1.291 | 34.79× |
| OpenABC c6288 | 2402 | 2.678 | pthread8 T8 | 0.423 | 6.33× |
| OpenABC sha256 | 18802 | 69.437 | pthread8 T8 | 3.837 | 18.10× |
| OpenABC aes | 30138 | 113.079 | pthread8 T8 | 4.118 | 27.46× |

各電路的 4096 patterns 最佳設定都是單執行緒。與原版比較的加速包括 API allocation、buffer reuse、tiling、SIMD、多核心等共同差異，不能直接拿上表加速比除以8，解讀為純多核心擴展效率。不同批次的原版時間也有差異，應使用同批 baseline。

## Case A：log2 的工作集與擴展性瓶頸

設定：65536 patterns，G1，dynamic thread schedule，thread chunk1。每個 tile 至少4 words，所以 G1 向量迴圈均可使用，避免原先 T8／G4 不進入完整 G4 區塊的混淆。

| Threads | Tile words | Request ms | Peak RSS MiB |
|---:|---:|---:|---:|
| 1 | 8 | 11.022 | 10.54 |
| 4 | 8 | 3.200 | 23.84 |
| 8 | 8 | 4.184 | 39.07 |
| 1 | 64 | 22.630 | 24.26 |
| 8 | 64 | 25.500 | 148.92 |

直接觀察到的結果：

- 固定8 threads，T64 比 T8 慢約 **6.09倍**；三個 seeds 都有此方向，並非一次離群值。
- 固定T8，4 threads 比8 threads快約 **1.31倍**，增加 worker 已無法持續受益。
- 固定T64，8 threads 甚至比1 thread慢；8-thread effective CPU cores 約7.23，表示程序用了多個 CPU，仍未換得較短延遲。
- 固定T8，1→4 threads 仍有約3.44倍收益，說明這個 backend 在較合適設定下能有效平行運算。

每個 worker 的 intermediate buffer 估算是 `nodes × tile_words × 8` bytes。log2 的 T8 約1.96 MiB／worker，T64 約15.69 MiB／worker；8 workers 分別約15.69與125.49 MiB，另有 inputs／outputs／graph 等。T64 仍有16個 tiles，足夠分給8 workers，不能只用「任務數不足」解釋它的退化。

這是**工作集與記憶體階層敏感性**的強烈案例；快取容量、記憶體流量、共享資源競爭與排程差異都是待確認原因。本機 WSL `perf` 無法取得 cycles／cache-misses，尚未證明特定 cache level 或 DRAM bandwidth 已飽和，也不能從 CPU 使用率推算 IPC。[perf 能力檢查](../results/compare/bottleneck-screen-20261211/logs/perf-capability.txt)。

建議用此 case 評估 tile 自動選擇、worker 數上限，以及未來在可用硬體 counters 的 Linux 主機上量測 LLC misses／memory bandwidth。

## Case B：router 的平行排程與 MPI 成本

`router` 僅348 nodes、60 PI、30 PO，適合放大「每份工作太小」的現象。追測固定G1並改變輸入量、thread與rank數，數值與圖表見 [router-overhead](../results/compare/bottleneck-20261211-analysis/router-overhead.png)。

4096 patterns、T8 的追測：單執行緒約0.01372 ms，pthread8約0.20771 ms；8 workers 反而慢約15.1倍。動態排程下，實際取得工作者的數量中位數只有2，即使共有8個tiles，較早執行的worker已可先取走多個短任務。這是細粒度工作無法攤平 thread 喚醒／同步／排程成本的案例，不是原版 gate 邏輯算錯。

同樣條件下，MPI1 rank 的 request 約0.02399 ms、MPI8 ranks約0.05468 ms；MPI8的 local compute約0.00552 ms，communication_ratio約65%。計算雖然變少，request並未下降。這個比例包含 MPI API wait／idle，不代表65%都花在網路傳輸；本次是單節點。

提高輸入量後，T8的追測如下：

| Patterns | CPU 1 thread ms | CPU 8 threads ms | MPI 1 rank ms | MPI 8 ranks ms | MPI8 local compute ms |
|---:|---:|---:|---:|---:|---:|
| 4096 | 0.01372 | 0.20771 | 0.02399 | 0.05468 | 0.00552 |
| 65536 | 0.18376 | 0.29091 | 0.29925 | 0.40129 | 0.03819 |
| 1048576 | 2.34363 | 1.13669 | 5.16700 | 5.00730 | 0.74579 |

約一百萬patterns時，pthread8終於比同backend單執行緒快約2.06倍；MPI由1增加到8 ranks，request仍約5 ms。MPI8 local compute只佔request約15%，其餘還有scatter／gather、packing、output整理、同步與等待等；不能把request減compute直接叫做純網路時間。這個case適合分別研究thread啟用門檻及MPI資料處理成本。

## Case C：router 的任務粒度硬上限

4096 patterns 只有64個64-bit words。當T64時，整個CPU工作只有1個tile；即使配置8 threads，最多也只有1個worker能處理該tile。當T8時有8個tiles，但工作仍短到多數worker可能來不及取得任務。

任務數可直接計算：`ceil(ceil(patterns/64) / tile_words)`。當任務數小於worker數時，單靠增加threads無法得到線性加速。這個case可用來驗證小輸入自動切回單執行緒、減少worker數，或調整tile與thread chunk的策略。

注意：這裡的 tile words、thread chunk、MPI chunk 是不同層次的參數。本次沒有做完整MPI chunk sweep，不能宣稱已找到最佳MPI chunk；追測MPI使用static分配。

## 重現方式與限制

在WSL／Linux的repository根目錄執行，使用新的prefix：

```bash
bash scripts/run_bottleneck_study.sh bottleneck-my-new-run
```

腳本依序建置、執行篩選、兩批追測與彙整；不會同時執行不同benchmark，以免彼此競爭CPU。`focus`模式可針對既有screen追加追測（prefix仍須全新）：

```bash
bash scripts/run_bottleneck_study.sh bottleneck-extra focus \
  results/compare/bottleneck-screen-20261211
```

只重建衍生分析，不重跑模擬：

```bash
python3 benchmarks/analyze_bottlenecks.py --runs \
  results/compare/bottleneck-screen-20261211 \
  results/compare/bottleneck-20261211-focus-log2 \
  results/compare/bottleneck-20261211-focus-router \
  --out results/compare/bottleneck-20261211-analysis
```

每次measured repeat都與ABC原版完整比對outputs，並獨立核對graph metadata。這是已測輸入的functional agreement，不是全部可能輸入的形式化證明。時間不含讀檔、解析、verification和process startup；短至數十微秒的case應看倍數差距與多seed方向，不應過度解讀微秒級排名。RSS含process setup／warmup／verification；rank peaks加總不等於同時job peak。CPU affinity採WSL暴露的虛擬拓撲，沒有證明實體P／E core配置，結果也不代表多節點效能。
