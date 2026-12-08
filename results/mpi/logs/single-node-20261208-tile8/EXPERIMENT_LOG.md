
### single-node-20261208-tile8_000 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：28.545436 ms；Max-rank process-lifetime Peak RSS：116.758 MiB。

### single-node-20261208-tile8_001 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.335596 ms；Max-rank process-lifetime Peak RSS：23.047 MiB。

### single-node-20261208-tile8_002 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.251488 ms；Max-rank process-lifetime Peak RSS：22.641 MiB。

### single-node-20261208-tile8_003 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.332394 ms；Max-rank process-lifetime Peak RSS：29.387 MiB。

### single-node-20261208-tile8_004 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.145993 ms；Max-rank process-lifetime Peak RSS：20.711 MiB。

### single-node-20261208-tile8_005 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.469260 ms；Max-rank process-lifetime Peak RSS：26.633 MiB。

### single-node-20261208-tile8_006 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：6.196446 ms；Max-rank process-lifetime Peak RSS：32.453 MiB。

### single-node-20261208-tile8_007 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.052731 ms；Max-rank process-lifetime Peak RSS：22.891 MiB。

### single-node-20261208-tile8_008 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "hardware", "thread_schedule": "static", "weights": "1,1,1,1"}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.202513 ms；Max-rank process-lifetime Peak RSS：29.754 MiB。

### single-node-20261208-tile8_009 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.168855 ms；Max-rank process-lifetime Peak RSS：22.891 MiB。

### single-node-20261208-tile8_010 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_simd", "simd": "packed"}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.710547 ms；Max-rank process-lifetime Peak RSS：29.719 MiB。

### single-node-20261208-tile8_011 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.076245 ms；Max-rank process-lifetime Peak RSS：22.891 MiB。

### single-node-20261208-tile8_012 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.212591 ms；Max-rank process-lifetime Peak RSS：20.484 MiB。

### single-node-20261208-tile8_013 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "guided", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.339984 ms；Max-rank process-lifetime Peak RSS：24.391 MiB。

### single-node-20261208-tile8_014 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.925629 ms；Max-rank process-lifetime Peak RSS：28.852 MiB。

### single-node-20261208-tile8_015 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "weighted", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.597864 ms；Max-rank process-lifetime Peak RSS：29.988 MiB。

### single-node-20261208-tile8_016 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：7.251839 ms；Max-rank process-lifetime Peak RSS：54.801 MiB。

### single-node-20261208-tile8_017 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.272604 ms；Max-rank process-lifetime Peak RSS：21.621 MiB。

### single-node-20261208-tile8_018 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：34.552500 ms；Max-rank process-lifetime Peak RSS：139.488 MiB。

### single-node-20261208-tile8_019 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.008741 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_020 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.050292 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_021 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_tiling", "tile_words": 1024}`

Correctness：PASS；3 warmups／10 repeats；Total median：24.561505 ms；Max-rank process-lifetime Peak RSS：132.961 MiB。

### single-node-20261208-tile8_022 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：8.329522 ms；Max-rank process-lifetime Peak RSS：51.191 MiB。

### single-node-20261208-tile8_023 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.148261 ms；Max-rank process-lifetime Peak RSS：21.094 MiB。

### single-node-20261208-tile8_024 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.971752 ms；Max-rank process-lifetime Peak RSS：33.559 MiB。

### single-node-20261208-tile8_025 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：6.684969 ms；Max-rank process-lifetime Peak RSS：24.340 MiB。

### single-node-20261208-tile8_026 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.491866 ms；Max-rank process-lifetime Peak RSS：29.672 MiB。

### single-node-20261208-tile8_027 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：6.041963 ms；Max-rank process-lifetime Peak RSS：28.488 MiB。

### single-node-20261208-tile8_028 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：14.756702 ms；Max-rank process-lifetime Peak RSS：117.070 MiB。

### single-node-20261208-tile8_029 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "static", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.152751 ms；Max-rank process-lifetime Peak RSS：29.754 MiB。

### single-node-20261208-tile8_030 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.444158 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_031 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "static", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.180033 ms；Max-rank process-lifetime Peak RSS：29.898 MiB。

### single-node-20261208-tile8_032 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.220819 ms；Max-rank process-lifetime Peak RSS：20.770 MiB。

### single-node-20261208-tile8_033 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.789773 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_034 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "weighted", "thread_schedule": "dynamic", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.541176 ms；Max-rank process-lifetime Peak RSS：29.996 MiB。

### single-node-20261208-tile8_035 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.610393 ms；Max-rank process-lifetime Peak RSS：30.551 MiB。

### single-node-20261208-tile8_036 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：10.447049 ms；Max-rank process-lifetime Peak RSS：29.676 MiB。

### single-node-20261208-tile8_037 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.258752 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_038 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.350444 ms；Max-rank process-lifetime Peak RSS：29.184 MiB。

### single-node-20261208-tile8_039 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.291213 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_040 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.050386 ms；Max-rank process-lifetime Peak RSS：28.539 MiB。

### single-node-20261208-tile8_041 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.953045 ms；Max-rank process-lifetime Peak RSS：28.828 MiB。

### single-node-20261208-tile8_042 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.149199 ms；Max-rank process-lifetime Peak RSS：28.512 MiB。

### single-node-20261208-tile8_043 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.620202 ms；Max-rank process-lifetime Peak RSS：23.453 MiB。

### single-node-20261208-tile8_044 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.744459 ms；Max-rank process-lifetime Peak RSS：30.137 MiB。

### single-node-20261208-tile8_045 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.938251 ms；Max-rank process-lifetime Peak RSS：27.887 MiB。

### single-node-20261208-tile8_046 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.296353 ms；Max-rank process-lifetime Peak RSS：29.711 MiB。

### single-node-20261208-tile8_047 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.498535 ms；Max-rank process-lifetime Peak RSS：30.457 MiB。

### single-node-20261208-tile8_048 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "dynamic", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.398168 ms；Max-rank process-lifetime Peak RSS：24.070 MiB。

### single-node-20261208-tile8_049 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1048576, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：23.178678 ms；Max-rank process-lifetime Peak RSS：157.328 MiB。

### single-node-20261208-tile8_050 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.131439 ms；Max-rank process-lifetime Peak RSS：28.809 MiB。

### single-node-20261208-tile8_051 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.556994 ms；Max-rank process-lifetime Peak RSS：22.762 MiB。

### single-node-20261208-tile8_052 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.253570 ms；Max-rank process-lifetime Peak RSS：23.141 MiB。

### single-node-20261208-tile8_053 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：2.030499 ms；Max-rank process-lifetime Peak RSS：28.688 MiB。

### single-node-20261208-tile8_054 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "full"}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.678648 ms；Max-rank process-lifetime Peak RSS：29.707 MiB。

### single-node-20261208-tile8_055 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 1024, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.025613 ms；Max-rank process-lifetime Peak RSS：23.266 MiB。

### single-node-20261208-tile8_056 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_groups", "groups": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.977235 ms；Max-rank process-lifetime Peak RSS：30.051 MiB。

### single-node-20261208-tile8_057 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1, "variant": "without_pthread"}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.075530 ms；Max-rank process-lifetime Peak RSS：28.203 MiB。

### single-node-20261208-tile8_058 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.993298 ms；Max-rank process-lifetime Peak RSS：28.719 MiB。

### single-node-20261208-tile8_059 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.200286 ms；Max-rank process-lifetime Peak RSS：23.266 MiB。

### single-node-20261208-tile8_060 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.284875 ms；Max-rank process-lifetime Peak RSS：21.195 MiB。

### single-node-20261208-tile8_061 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 4096, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.081056 ms；Max-rank process-lifetime Peak RSS：23.266 MiB。

### single-node-20261208-tile8_062 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 16384, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.325591 ms；Max-rank process-lifetime Peak RSS：23.266 MiB。

### single-node-20261208-tile8_063 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：10.818923 ms；Max-rank process-lifetime Peak RSS：29.609 MiB。

### single-node-20261208-tile8_064 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.127750 ms；Max-rank process-lifetime Peak RSS：29.664 MiB。

### single-node-20261208-tile8_065 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "hardware", "thread_schedule": "dynamic", "weights": "1,1,1,1"}`

Correctness：PASS；3 warmups／10 repeats；Total median：4.869143 ms；Max-rank process-lifetime Peak RSS：29.742 MiB。

### single-node-20261208-tile8_066 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.005441 ms；Max-rank process-lifetime Peak RSS：23.266 MiB。

### single-node-20261208-tile8_067 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：6.507254 ms；Max-rank process-lifetime Peak RSS：28.250 MiB。

### single-node-20261208-tile8_068 — groups

設定：`{"experiment": "groups", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "groups": 2}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.666161 ms；Max-rank process-lifetime Peak RSS：29.906 MiB。

### single-node-20261208-tile8_069 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "variant": "without_buffer_recycling", "buffer_recycling": 0}`

Correctness：PASS；3 warmups／10 repeats；Total median：6.732587 ms；Max-rank process-lifetime Peak RSS：29.535 MiB。

### single-node-20261208-tile8_070 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.441623 ms；Max-rank process-lifetime Peak RSS：29.168 MiB。

### single-node-20261208-tile8_071 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 262144, "kind": "cpu", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.909342 ms；Max-rank process-lifetime Peak RSS：32.625 MiB。

### single-node-20261208-tile8_072 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 2, "threads": 4}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.807616 ms；Max-rank process-lifetime Peak RSS：27.500 MiB。

### single-node-20261208-tile8_073 — hierarchical_scheduling

設定：`{"experiment": "hierarchical_scheduling", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 4, "threads": 2, "mpi_schedule": "guided", "thread_schedule": "static", "weights": ""}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.394148 ms；Max-rank process-lifetime Peak RSS：24.406 MiB。

### single-node-20261208-tile8_074 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "bar", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.614152 ms；Max-rank process-lifetime Peak RSS：26.688 MiB。

### single-node-20261208-tile8_075 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.762401 ms；Max-rank process-lifetime Peak RSS：41.059 MiB。

### single-node-20261208-tile8_076 — strong_scaling_single_node

設定：`{"experiment": "strong_scaling_single_node", "circuit": "multiplier", "patterns": 65536, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：5.217609 ms；Max-rank process-lifetime Peak RSS：28.594 MiB。

### single-node-20261208-tile8_077 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 64, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.015352 ms；Max-rank process-lifetime Peak RSS：20.938 MiB。

### single-node-20261208-tile8_078 — pattern_crossover

設定：`{"experiment": "pattern_crossover", "circuit": "adder", "patterns": 256, "kind": "mpi", "ranks": 8, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：0.037399 ms；Max-rank process-lifetime Peak RSS：20.949 MiB。

### single-node-20261208-tile8_079 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "adder", "patterns": 65536, "kind": "mpi", "ranks": 1, "threads": 8}`

Correctness：PASS；3 warmups／10 repeats；Total median：1.835329 ms；Max-rank process-lifetime Peak RSS：30.809 MiB。

### single-node-20261208-tile8_080 — fixed_resources

設定：`{"experiment": "fixed_resources", "circuit": "multiplier", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 1}`

Correctness：PASS；3 warmups／10 repeats；Total median：10.545670 ms；Max-rank process-lifetime Peak RSS：23.379 MiB。

### single-node-20261208-tile8_081 — ablation

設定：`{"experiment": "ablation", "circuit": "multiplier", "patterns": 65536, "kind": "cpu", "ranks": 1, "threads": 8, "variant": "without_mpi"}`

Correctness：PASS；3 warmups／10 repeats；Total median：3.438395 ms；Max-rank process-lifetime Peak RSS：23.379 MiB。
