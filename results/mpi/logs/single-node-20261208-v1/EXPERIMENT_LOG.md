
### single-node-20261208-v1_000 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.708117 ms；Max-rank process-lifetime Peak RSS：29.375 MiB。

### single-node-20261208-v1_001 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 1, "thread_chunk": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.589885 ms；Max-rank process-lifetime Peak RSS：47.340 MiB。

### single-node-20261208-v1_002 — communication

設定：`{"experiment": "communication", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "layout": "rank-major", "communication": "nonblocking"}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.473447 ms；Max-rank process-lifetime Peak RSS：52.848 MiB。

### single-node-20261208-v1_003 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "weighted", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：24.087681 ms；Max-rank process-lifetime Peak RSS：53.398 MiB。

### single-node-20261208-v1_004 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：17.703198 ms；Max-rank process-lifetime Peak RSS：117.324 MiB。

### single-node-20261208-v1_005 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：15.444371 ms；Max-rank process-lifetime Peak RSS：41.430 MiB。

### single-node-20261208-v1_006 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 4, "thread_chunk": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.184980 ms；Max-rank process-lifetime Peak RSS：47.898 MiB。

### single-node-20261208-v1_007 — memory_tiling

設定：`{"experiment": "memory_tiling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "tile_words": 64}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.721571 ms；Max-rank process-lifetime Peak RSS：53.488 MiB。

### single-node-20261208-v1_008 — communication

設定：`{"experiment": "communication", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "layout": "per-pi", "communication": "nonblocking"}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.332139 ms；Max-rank process-lifetime Peak RSS：52.551 MiB。

### single-node-20261208-v1_009 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "guided", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.354082 ms；Max-rank process-lifetime Peak RSS：47.816 MiB。

### single-node-20261208-v1_010 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "weighted", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.457986 ms；Max-rank process-lifetime Peak RSS：52.801 MiB。

### single-node-20261208-v1_011 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.373760 ms；Max-rank process-lifetime Peak RSS：31.117 MiB。

### single-node-20261208-v1_012 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "multiplier", "patterns": 16384, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.944917 ms；Max-rank process-lifetime Peak RSS：35.812 MiB。

### single-node-20261208-v1_013 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：20.132420 ms；Max-rank process-lifetime Peak RSS：35.215 MiB。

### single-node-20261208-v1_014 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "multiplier", "patterns": 32768, "kind": "mpi", "ranks": 2, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：9.215861 ms；Max-rank process-lifetime Peak RSS：37.270 MiB。

### single-node-20261208-v1_015 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.136857 ms；Max-rank process-lifetime Peak RSS：21.223 MiB。

### single-node-20261208-v1_016 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：12.410441 ms；Max-rank process-lifetime Peak RSS：121.941 MiB。

### single-node-20261208-v1_017 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_buffer_recycling", "buffer_recycling": 0}`

Correctness：PASS；3 warmups／10 repeats；Total median：30.636097 ms；Max-rank process-lifetime Peak RSS：53.289 MiB。

### single-node-20261208-v1_018 — communication

設定：`{"experiment": "communication", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "layout": "rank-major", "communication": "blocking"}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.474086 ms；Max-rank process-lifetime Peak RSS：53.258 MiB。

### single-node-20261208-v1_019 — communication

設定：`{"experiment": "communication", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "layout": "per-pi", "communication": "blocking"}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.257414 ms；Max-rank process-lifetime Peak RSS：52.480 MiB。

### single-node-20261208-v1_020 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.577107 ms；Max-rank process-lifetime Peak RSS：24.801 MiB。

### single-node-20261208-v1_021 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.140696 ms；Max-rank process-lifetime Peak RSS：37.617 MiB。

### single-node-20261208-v1_022 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：9.248262 ms；Max-rank process-lifetime Peak RSS：51.059 MiB。

### single-node-20261208-v1_023 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.161870 ms；Max-rank process-lifetime Peak RSS：47.645 MiB。

### single-node-20261208-v1_024 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "multiplier", "patterns": 131072, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：44.395088 ms；Max-rank process-lifetime Peak RSS：45.473 MiB。

### single-node-20261208-v1_025 — cpu_baselines

設定：`{"experiment": "cpu_baselines", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 1, "simd": "avx2"}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.090038 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_026 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.418391 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_027 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.110761 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_028 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 16, "thread_chunk": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：17.543861 ms；Max-rank process-lifetime Peak RSS：49.199 MiB。

### single-node-20261208-v1_029 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.278966 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_030 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.762459 ms；Max-rank process-lifetime Peak RSS：28.891 MiB。

### single-node-20261208-v1_031 — memory_tiling

設定：`{"experiment": "memory_tiling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "tile_words": 128}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.799517 ms；Max-rank process-lifetime Peak RSS：79.996 MiB。

### single-node-20261208-v1_032 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.612584 ms；Max-rank process-lifetime Peak RSS：23.176 MiB。

### single-node-20261208-v1_033 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.061616 ms；Max-rank process-lifetime Peak RSS：34.477 MiB。

### single-node-20261208-v1_034 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 4, "thread_chunk": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：17.845854 ms；Max-rank process-lifetime Peak RSS：34.496 MiB。

### single-node-20261208-v1_035 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.247743 ms；Max-rank process-lifetime Peak RSS：21.441 MiB。

### single-node-20261208-v1_036 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.015015 ms；Max-rank process-lifetime Peak RSS：20.977 MiB。

### single-node-20261208-v1_037 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 16, "thread_chunk": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：19.366445 ms；Max-rank process-lifetime Peak RSS：49.387 MiB。

### single-node-20261208-v1_038 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.307185 ms；Max-rank process-lifetime Peak RSS：39.773 MiB。

### single-node-20261208-v1_039 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "static", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：20.921875 ms；Max-rank process-lifetime Peak RSS：53.074 MiB。

### single-node-20261208-v1_040 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.249912 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_041 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.934154 ms；Max-rank process-lifetime Peak RSS：53.039 MiB。

### single-node-20261208-v1_042 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.008793 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_043 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.348398 ms；Max-rank process-lifetime Peak RSS：22.082 MiB。

### single-node-20261208-v1_044 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.773443 ms；Max-rank process-lifetime Peak RSS：33.133 MiB。

### single-node-20261208-v1_045 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.584137 ms；Max-rank process-lifetime Peak RSS：34.316 MiB。

### single-node-20261208-v1_046 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "adder", "patterns": 16384, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.379953 ms；Max-rank process-lifetime Peak RSS：23.750 MiB。

### single-node-20261208-v1_047 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.162652 ms；Max-rank process-lifetime Peak RSS：29.031 MiB。

### single-node-20261208-v1_048 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：30.541140 ms；Max-rank process-lifetime Peak RSS：140.383 MiB。

### single-node-20261208-v1_049 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.439182 ms；Max-rank process-lifetime Peak RSS：29.574 MiB。

### single-node-20261208-v1_050 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.132440 ms；Max-rank process-lifetime Peak RSS：20.430 MiB。

### single-node-20261208-v1_051 — reuse

設定：`{"experiment": "reuse", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "buffer_recycling": 0, "metadata_reuse": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：29.339802 ms；Max-rank process-lifetime Peak RSS：53.078 MiB。

### single-node-20261208-v1_052 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_simd", "simd": "packed"}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.560886 ms；Max-rank process-lifetime Peak RSS：52.996 MiB。

### single-node-20261208-v1_053 — reuse

設定：`{"experiment": "reuse", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "buffer_recycling": 0, "metadata_reuse": 0}`

Correctness：PASS；3 warmups／10 repeats；Total median：30.499006 ms；Max-rank process-lifetime Peak RSS：53.262 MiB。

### single-node-20261208-v1_054 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.103379 ms；Max-rank process-lifetime Peak RSS：29.062 MiB。

### single-node-20261208-v1_055 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.539424 ms；Max-rank process-lifetime Peak RSS：31.926 MiB。

### single-node-20261208-v1_056 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 64}`

Correctness：PASS；3 warmups／10 repeats；Total median：15.966426 ms；Max-rank process-lifetime Peak RSS：36.320 MiB。

### single-node-20261208-v1_057 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "hardware", "thread_schedule": "dynamic", "weights": "1,1,1,1"}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.584378 ms；Max-rank process-lifetime Peak RSS：53.031 MiB。

### single-node-20261208-v1_058 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：20.940056 ms；Max-rank process-lifetime Peak RSS：80.062 MiB。

### single-node-20261208-v1_059 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.104318 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_060 — cpu_baselines

設定：`{"experiment": "cpu_baselines", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 1, "simd": "packed"}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.105250 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_061 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.205755 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_062 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.485021 ms；Max-rank process-lifetime Peak RSS：31.062 MiB。

### single-node-20261208-v1_063 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.767319 ms；Max-rank process-lifetime Peak RSS：23.570 MiB。

### single-node-20261208-v1_064 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "adder", "patterns": 32768, "kind": "mpi", "ranks": 2, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.706743 ms；Max-rank process-lifetime Peak RSS：25.574 MiB。

### single-node-20261208-v1_065 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.260170 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_066 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.007965 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_067 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.148536 ms；Max-rank process-lifetime Peak RSS：41.777 MiB。

### single-node-20261208-v1_068 — communication

設定：`{"experiment": "communication", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "input_distribution": "distributed"}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.783454 ms；Max-rank process-lifetime Peak RSS：50.789 MiB。

### single-node-20261208-v1_069 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.983336 ms；Max-rank process-lifetime Peak RSS：116.160 MiB。

### single-node-20261208-v1_070 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.855130 ms；Max-rank process-lifetime Peak RSS：159.574 MiB。

### single-node-20261208-v1_071 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.194164 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_072 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.690407 ms；Max-rank process-lifetime Peak RSS：29.531 MiB。

### single-node-20261208-v1_073 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：19.326294 ms；Max-rank process-lifetime Peak RSS：39.871 MiB。

### single-node-20261208-v1_074 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.192479 ms；Max-rank process-lifetime Peak RSS：20.770 MiB。

### single-node-20261208-v1_075 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.027999 ms；Max-rank process-lifetime Peak RSS：23.438 MiB。

### single-node-20261208-v1_076 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.159719 ms；Max-rank process-lifetime Peak RSS：29.609 MiB。

### single-node-20261208-v1_077 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.212730 ms；Max-rank process-lifetime Peak RSS：20.566 MiB。

### single-node-20261208-v1_078 — reuse

設定：`{"experiment": "reuse", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "buffer_recycling": 1, "metadata_reuse": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：26.612757 ms；Max-rank process-lifetime Peak RSS：52.855 MiB。

### single-node-20261208-v1_079 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "full"}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.906903 ms；Max-rank process-lifetime Peak RSS：53.305 MiB。

### single-node-20261208-v1_080 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 32}`

Correctness：PASS；3 warmups／10 repeats；Total median：28.280276 ms；Max-rank process-lifetime Peak RSS：36.219 MiB。

### single-node-20261208-v1_081 — reuse

設定：`{"experiment": "reuse", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "buffer_recycling": 1, "metadata_reuse": 0}`

Correctness：PASS；3 warmups／10 repeats；Total median：24.301187 ms；Max-rank process-lifetime Peak RSS：53.129 MiB。

### single-node-20261208-v1_082 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.695211 ms；Max-rank process-lifetime Peak RSS：52.828 MiB。

### single-node-20261208-v1_083 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 1, "thread_chunk": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.577165 ms；Max-rank process-lifetime Peak RSS：47.277 MiB。

### single-node-20261208-v1_084 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.039720 ms；Max-rank process-lifetime Peak RSS：21.133 MiB。

### single-node-20261208-v1_085 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.881210 ms；Max-rank process-lifetime Peak RSS：53.070 MiB。

### single-node-20261208-v1_086 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.773172 ms；Max-rank process-lifetime Peak RSS：40.297 MiB。

### single-node-20261208-v1_087 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.537431 ms；Max-rank process-lifetime Peak RSS：23.598 MiB。

### single-node-20261208-v1_088 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1, "variant": "without_pthread"}`

Correctness：PASS；3 warmups／10 repeats；Total median：20.350324 ms；Max-rank process-lifetime Peak RSS：39.523 MiB。

### single-node-20261208-v1_089 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.872676 ms；Max-rank process-lifetime Peak RSS：52.770 MiB。

### single-node-20261208-v1_090 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.075439 ms；Max-rank process-lifetime Peak RSS：23.598 MiB。

### single-node-20261208-v1_091 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_tiling", "tile_words": 1024}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.214825 ms；Max-rank process-lifetime Peak RSS：79.398 MiB。

### single-node-20261208-v1_092 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.403397 ms；Max-rank process-lifetime Peak RSS：23.598 MiB。

### single-node-20261208-v1_093 — memory_tiling

設定：`{"experiment": "memory_tiling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "tile_words": 32}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.663217 ms；Max-rank process-lifetime Peak RSS：39.703 MiB。

### single-node-20261208-v1_094 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 1, "thread_chunk": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.199210 ms；Max-rank process-lifetime Peak RSS：34.125 MiB。

### single-node-20261208-v1_095 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 16}`

Correctness：PASS；3 warmups／10 repeats；Total median：17.906749 ms；Max-rank process-lifetime Peak RSS：35.926 MiB。

### single-node-20261208-v1_096 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 4, "thread_chunk": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.819780 ms；Max-rank process-lifetime Peak RSS：47.809 MiB。

### single-node-20261208-v1_097 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.568517 ms；Max-rank process-lifetime Peak RSS：29.156 MiB。

### single-node-20261208-v1_098 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "hardware", "thread_schedule": "static", "weights": "1,1,1,1"}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.694767 ms；Max-rank process-lifetime Peak RSS：52.945 MiB。

### single-node-20261208-v1_099 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.128353 ms；Max-rank process-lifetime Peak RSS：53.168 MiB。

### single-node-20261208-v1_100 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "guided", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.739702 ms；Max-rank process-lifetime Peak RSS：47.566 MiB。

### single-node-20261208-v1_101 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：6.358953 ms；Max-rank process-lifetime Peak RSS：57.328 MiB。

### single-node-20261208-v1_102 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：13.552925 ms；Max-rank process-lifetime Peak RSS：41.262 MiB。

### single-node-20261208-v1_103 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.566368 ms；Max-rank process-lifetime Peak RSS：29.062 MiB。

### single-node-20261208-v1_104 — memory_tiling

設定：`{"experiment": "memory_tiling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "tile_words": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.251569 ms；Max-rank process-lifetime Peak RSS：29.566 MiB。

### single-node-20261208-v1_105 — cpu_baselines

設定：`{"experiment": "cpu_baselines", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 1, "simd": "scalar"}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.611086 ms；Max-rank process-lifetime Peak RSS：23.938 MiB。

### single-node-20261208-v1_106 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.493108 ms；Max-rank process-lifetime Peak RSS：31.605 MiB。

### single-node-20261208-v1_107 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.653729 ms；Max-rank process-lifetime Peak RSS：23.938 MiB。

### single-node-20261208-v1_108 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.137969 ms；Max-rank process-lifetime Peak RSS：47.992 MiB。

### single-node-20261208-v1_109 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.955336 ms；Max-rank process-lifetime Peak RSS：33.660 MiB。

### single-node-20261208-v1_110 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "static", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.824657 ms；Max-rank process-lifetime Peak RSS：53.113 MiB。

### single-node-20261208-v1_111 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_groups", "groups": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.220127 ms；Max-rank process-lifetime Peak RSS：52.895 MiB。

### single-node-20261208-v1_112 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 128}`

Correctness：PASS；3 warmups／10 repeats；Total median：20.380760 ms；Max-rank process-lifetime Peak RSS：36.160 MiB。

### single-node-20261208-v1_113 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.592029 ms；Max-rank process-lifetime Peak RSS：28.406 MiB。

### single-node-20261208-v1_114 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8, "variant": "without_mpi"}`

Correctness：PASS；3 warmups／10 repeats；Total median：21.210202 ms；Max-rank process-lifetime Peak RSS：116.035 MiB。

### single-node-20261208-v1_115 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.956500 ms；Max-rank process-lifetime Peak RSS：134.285 MiB。

### single-node-20261208-v1_116 — weak_scaling_single_node

設定：`{"experiment": "weak_scaling_single_node", "circuit": "adder", "patterns": 131072, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.444377 ms；Max-rank process-lifetime Peak RSS：36.734 MiB。

### single-node-20261208-v1_117 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：19.365217 ms；Max-rank process-lifetime Peak RSS：40.324 MiB。

### single-node-20261208-v1_118 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.829282 ms；Max-rank process-lifetime Peak RSS：39.988 MiB。

### single-node-20261208-v1_119 — two_level_chunks

設定：`{"experiment": "two_level_chunks", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "mpi_chunk": 16, "thread_chunk": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：20.661076 ms；Max-rank process-lifetime Peak RSS：48.848 MiB。

### single-node-20261208-v1_120 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.559110 ms；Max-rank process-lifetime Peak RSS：35.621 MiB。

### single-node-20261208-v1_121 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：17.903454 ms；Max-rank process-lifetime Peak RSS：24.059 MiB。

### single-node-20261208-v1_122 — mpi_chunk

設定：`{"experiment": "mpi_chunk", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1, "mpi_schedule": "dynamic", "mpi_chunk": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：22.375617 ms；Max-rank process-lifetime Peak RSS：34.777 MiB。
