# Router／log2 校準與門檻：核心實際差異

以下為相對本次開始時已提交版本的核心差異。一般CLI、實驗、測試及分析腳本另見對應原始碼。

```diff
diff --git a/benchmarks/compare_worker.cpp b/benchmarks/compare_worker.cpp
index ad2d3f322..73890a479 100644
--- a/benchmarks/compare_worker.cpp
+++ b/benchmarks/compare_worker.cpp
@@ -156,6 +156,7 @@ int main(int argc,char** argv) {
         std::vector<uint64_t> current_output;
         bool reference_ready=!cfg.reference_file.empty();
         double setup_ms=(now()-process_start)*1000;
+        double first_request_ms=0;
         for(int repeat=-cfg.warmup;repeat<cfg.repeat;++repeat) {
             Vec_Wrd_t* original_output=nullptr;Vec_Int_t* scalar_output=nullptr;
             if(pool)pool->reset_stats();
@@ -176,6 +177,7 @@ int main(int argc,char** argv) {
             if(cfg.patterns%64)for(size_t o=0;o<pos;++o)values[o*words+words-1]&=(uint64_t(1)<<(cfg.patterns%64))-1;
             double output_processing_ms=(now()-processing_start)*1000;
             double total_ms=(now()-start)*1000;
+            if(repeat==-cfg.warmup)first_request_ms=total_ms;
             getrusage(RUSAGE_SELF,&after);
             auto milliseconds=[](timeval value){return value.tv_sec*1000.0+value.tv_usec/1000.0;};
             double cpu_user_ms=milliseconds(after.ru_utime)-milliseconds(before.ru_utime);
@@ -197,8 +199,21 @@ int main(int argc,char** argv) {
                     {"actual_busy_threads",busy},{"thread_buffer_bytes",thread_bytes},{"thread_stats",threads},{"timing_scope","loaded inputs -> simulator API -> packed output and tail mask; validation/I/O excluded"}});
                 row["cpu_user_ms"]=cpu_user_ms;row["cpu_system_ms"]=cpu_system_ms;
                 row["cpu_policy"]=cfg.cpu_policy;
+                row["cpu_min_gate_words"]=cfg.min_gate_words;
                 row["effective_tile_words"]=pool?pool->effective_tile():cfg.tile;
                 row["effective_workers"]=pool?pool->effective_workers():1;
+                row["cpu_tuning_total_ms"]=pool?pool->tuning_ms():0;
+                row["first_request_ms"]=first_request_ms;
+                row["cpu_tuning_last_ms"]=pool?pool->last_tuning_ms():0;
+                row["cpu_tuning_calls"]=pool?pool->tuning_count():0;
+                row["cpu_tune_cache_hits"]=pool?pool->tuning_cache_hits():0;
+                row["cpu_tune_cache_hit"]=pool?pool->tuning_cache_hit():false;
+                if(pool && repeat==0) {
+                    row["cpu_tuning_trials"]=Json::array();
+                    for(auto trial:pool->tuning_trials())row["cpu_tuning_trials"].push_back({
+                        {"words",trial.words},{"workers",trial.workers},{"tile_words",trial.tile},
+                        {"batch",trial.batch},{"median_ms",trial.median_ms}});
+                }
                 row["graph_loader"]=engine=="current"?"ABC Mini_AigerRead":"independent binary AIGER decode + ABC Gia_ManAppend constructors, no simplification";
                 row["effective_cpu_cores"]=(cpu_user_ms+cpu_system_ms)/total_ms;
                 row["cpu_utilization_percent"]=(cpu_user_ms+cpu_system_ms)/total_ms/cfg.threads*100;
diff --git a/include/mpi/cpu_backend.hpp b/include/mpi/cpu_backend.hpp
index ef8c08958..5895f8fd0 100644
--- a/include/mpi/cpu_backend.hpp
+++ b/include/mpi/cpu_backend.hpp
@@ -10,6 +10,7 @@
 #include <immintrin.h>
 #include <limits>
 #include <numeric>
+#include <random>
 #include <pthread.h>
 #include <sched.h>
 #include <stdexcept>
@@ -124,6 +125,8 @@ struct Config {
     uint64_t patterns=65536,seed=42;
     size_t tile=64,mpi_chunk=4,thread_chunk=1;
     int threads=1,groups=4,warmup=3,repeat=10;
+    int tune_repeats=3;
+    size_t min_gate_words=128U<<10;
     bool verify=false,recycle=true,metadata_reuse=true;
 };
 inline Config options(int argc,char** argv) {
@@ -159,12 +162,16 @@ inline Config options(int argc,char** argv) {
         else if(k=="--output-file") c.output_file=v;
         else if(k=="--metadata-file") c.metadata_file=v;
         else if(k=="--cpu-policy") c.cpu_policy=v;
+        else if(k=="--cpu-tune-repeats") c.tune_repeats=std::stoi(v);
+        else if(k=="--cpu-min-gate-words") c.min_gate_words=std::stoull(v);
         else throw std::runtime_error("Unknown option: "+k);
     }
     if(!c.patterns || c.patterns>(UINT64_C(1)<<34) || c.threads<1 || c.threads>1024 || !c.tile || c.tile>(1U<<20) || !c.thread_chunk || c.thread_chunk>(1U<<20) || !c.mpi_chunk || c.mpi_chunk>(1U<<20) || c.repeat<1 || c.warmup<0)
         throw std::runtime_error("Invalid sizes");
     if(c.thread_schedule!="static" && c.thread_schedule!="dynamic") throw std::runtime_error("Bad thread schedule");
-    if(c.cpu_policy!="fixed" && c.cpu_policy!="adaptive") throw std::runtime_error("Bad CPU policy: fixed or adaptive");
+    if(c.cpu_policy!="fixed" && c.cpu_policy!="adaptive" && c.cpu_policy!="autotune") throw std::runtime_error("Bad CPU policy: fixed, adaptive or autotune");
+    if(c.tune_repeats<1 || c.tune_repeats>9)throw std::runtime_error("CPU tune repeats must be 1..9");
+    if(!c.min_gate_words || c.min_gate_words>(1U<<30))throw std::runtime_error("CPU min gate-words must be 1..2^30");
     if(c.input_distribution!="centralized" && c.input_distribution!="distributed") throw std::runtime_error("Bad input distribution");
     if(c.layout!="rank-major" && c.layout!="per-pi") throw std::runtime_error("Supported layouts: rank-major, per-pi");
     if(c.communication!="blocking" && c.communication!="nonblocking") throw std::runtime_error("Supported communication: blocking, nonblocking (wait immediately; no overlap claim)");
@@ -194,6 +201,10 @@ struct Worker {
     size_t tiles=0; double elapsed=0;
 };
 class Pool {
+public:
+    struct Plan {size_t workers,tile;};
+    struct Trial {size_t words,workers,tile,batch;double median_ms;};
+private:
     const Circuit& circuit; Config config; Kernel kernel;
     bool optimized;
     pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
@@ -204,6 +215,11 @@ class Pool {
     const std::vector<uint64_t>* input=nullptr;
     std::vector<uint64_t>* output=nullptr;
     size_t words=0,tiles=0,run_tile=0,active_workers=0;
+    std::vector<std::pair<size_t,Plan>> tuning_cache;
+    std::vector<Trial> trials;
+    double tuning_total_ms=0,tuning_last_ms=0;
+    size_t tuning_calls=0,cache_hits=0;
+    bool last_cache_hit=false;
     template<int G> __attribute__((target("avx2"))) void evaluate_avx(uint64_t* values,size_t n) {
         // Dispatch once per tile, allowing the per-gate AVX kernel to inline.
         for(const auto& g:circuit.gates) avx<G>(values+size_t(g.id)*n,values+size_t(g.a>>1)*n,
@@ -270,7 +286,7 @@ class Pool {
         pthread_mutex_unlock(&p.mutex); return nullptr;
     }
 public:
-    Pool(const Circuit& c,const Config& cfg,const std::vector<int>& cpus):circuit(c),config(cfg),kernel(select_kernel(cfg.simd,cfg.groups)),optimized(cfg.cpu_policy=="adaptive"),workers(cfg.threads) {
+    Pool(const Circuit& c,const Config& cfg,const std::vector<int>& cpus):circuit(c),config(cfg),kernel(select_kernel(cfg.simd,cfg.groups)),optimized(cfg.cpu_policy!="fixed"),workers(cfg.threads) {
         if(cpus.size()<workers.size()) throw std::runtime_error("Insufficient allowed CPUs");
         for(size_t t=0;t<workers.size();++t) {
             auto& w=workers[t];w.id=t;w.cpu=cpus[t];w.pool=this;
@@ -286,24 +302,24 @@ public:
         pthread_cond_destroy(&ready);pthread_cond_destroy(&done);pthread_mutex_destroy(&mutex);
     }
     void reset_stats() { for(auto& w:workers) {w.tiles=0;w.elapsed=0;} }
-    void run(const std::vector<uint64_t>& in,std::vector<uint64_t>& out,size_t nw) {
+private:
+    Plan heuristic(size_t nw) const {
+        Plan p{workers.size(),config.tile};
+        constexpr size_t worker_budget=2U<<20,total_budget=8U<<20;
+        size_t cap=std::max<size_t>(4,worker_budget/(size_t(circuit.nodes)*8));
+        size_t power=4;while(power<=cap/2)power*=2;
+        p.tile=std::min(p.tile,power);
+        size_t per_worker=size_t(circuit.nodes)*std::min(p.tile,nw)*8;
+        size_t enough_work=std::max<size_t>(1,size_t(circuit.gates.size())*nw/config.min_gate_words);
+        p.workers=std::max<size_t>(1,std::min({p.workers,enough_work,
+            std::max<size_t>(1,total_budget/std::max<size_t>(1,per_worker)),(nw+p.tile-1)/p.tile}));
+        return p;
+    }
+    void run_plan(const std::vector<uint64_t>& in,std::vector<uint64_t>& out,size_t nw,Plan p) {
         out.resize(circuit.po.size()*nw);
         if(!nw) return;
-        input=&in;output=&out;words=nw;run_tile=config.tile;active_workers=workers.size();
-        if(optimized) {
-            // Conservative working-set budgets, not claims about physical caches.
-            // User tile/threads remain upper bounds; policy is explicit/opt-in.
-            constexpr size_t worker_budget=2U<<20,total_budget=8U<<20;
-            size_t cap=std::max<size_t>(4,worker_budget/(size_t(circuit.nodes)*8));
-            size_t power=4;while(power<=cap/2)power*=2;
-            run_tile=std::min(run_tile,power);
-            size_t per_worker=size_t(circuit.nodes)*std::min(run_tile,words)*8;
-            size_t enough_work=std::max<size_t>(1,size_t(circuit.gates.size())*words/(128U<<10));
-            active_workers=std::max<size_t>(1,std::min({active_workers,enough_work,
-                std::max<size_t>(1,total_budget/std::max<size_t>(1,per_worker))}));
-        }
+        input=&in;output=&out;words=nw;run_tile=p.tile;active_workers=p.workers;
         tiles=(nw+run_tile-1)/run_tile;
-        if(optimized)active_workers=std::min(active_workers,tiles);
         next=0;
         if(active_workers==1) {execute(workers[0]);return;}
         pthread_mutex_lock(&mutex);finished=0;++generation;pthread_cond_broadcast(&ready);
@@ -316,6 +332,82 @@ public:
         while(finished<workers.size()-size_t(optimized)) pthread_cond_wait(&done,&mutex);
         pthread_mutex_unlock(&mutex);
     }
+    Plan tune(const std::vector<uint64_t>& in,size_t nw) {
+        trials.clear();std::vector<Plan> candidates;
+        auto add=[&](Plan p){
+            p.tile=std::max<size_t>(1,std::min({p.tile,config.tile,nw}));
+            p.workers=std::max<size_t>(1,std::min({p.workers,workers.size(),(nw+p.tile-1)/p.tile}));
+            if(uint64_t(circuit.nodes)*p.tile*8*p.workers>32U*1024*1024 && p.workers>1)return;
+            for(auto old:candidates)if(old.tile==p.tile && old.workers==p.workers)return;
+            candidates.push_back(p);
+        };
+        add(heuristic(nw));
+        for(size_t t:{size_t(1),size_t(2),size_t(4),workers.size()})
+            for(size_t tile:{size_t(4),size_t(8),size_t(16),config.tile})add({t,tile});
+        std::mt19937 rng(uint32_t(mix(nw^uint64_t(circuit.nodes))));
+        std::shuffle(candidates.begin(),candidates.end(),rng);
+        std::vector<uint64_t> reference,scratch;
+        run_plan(in,reference,nw,{1,std::min<size_t>(8,config.tile)});
+        std::vector<size_t> batches;
+        std::vector<std::vector<double>> timings(candidates.size());
+        for(auto p:candidates) {
+            run_plan(in,scratch,nw,p); // Allocate/touch buffers before the pilot.
+            double tick=now();run_plan(in,scratch,nw,p);
+            double seconds=std::max(now()-tick,1e-9);
+            if(scratch!=reference)throw std::runtime_error("CPU tuning candidate output mismatch");
+            batches.push_back(std::max<size_t>(1,std::min<size_t>(64,size_t(.0002/seconds))));
+        }
+        std::vector<size_t> order(candidates.size());std::iota(order.begin(),order.end(),0);
+        for(int r=0;r<config.tune_repeats;++r) {
+            std::shuffle(order.begin(),order.end(),rng);
+            for(size_t i:order) {
+                double tick=now();
+                for(size_t k=0;k<batches[i];++k)run_plan(in,scratch,nw,candidates[i]);
+                timings[i].push_back((now()-tick)*1000/batches[i]);
+                if(scratch!=reference)throw std::runtime_error("CPU tuning candidate output mismatch");
+            }
+        }
+        double best=std::numeric_limits<double>::max();
+        for(size_t i=0;i<candidates.size();++i) {
+            auto& times=timings[i];std::sort(times.begin(),times.end());double median=times[times.size()/2];
+            trials.push_back({nw,candidates[i].workers,candidates[i].tile,batches[i],median});best=std::min(best,median);
+        }
+        Plan selected=candidates[0];bool found=false;
+        for(size_t i=0;i<candidates.size();++i)if(trials[i].median_ms<=best*1.05) {
+            auto p=candidates[i];
+            if(!found || p.workers<selected.workers || (p.workers==selected.workers && p.tile<selected.tile)){selected=p;found=true;}
+        }
+        // Free calibration buffers before the selected plan starts. VmHWM
+        // still includes calibration; live buffer telemetry reflects reuse.
+        for(auto& w:workers)std::vector<uint64_t>().swap(w.buffer);
+        reset_stats();
+        return selected;
+    }
+public:
+    void run(const std::vector<uint64_t>& in,std::vector<uint64_t>& out,size_t nw) {
+        tuning_last_ms=0;last_cache_hit=false;
+        if(!nw){out.clear();run_tile=config.tile;active_workers=0;return;}
+        Plan p{workers.size(),config.tile};
+        if(config.cpu_policy=="adaptive")p=heuristic(nw);
+        else if(config.cpu_policy=="autotune") {
+            bool found=false;
+            for(auto cached:tuning_cache)if(cached.first==nw){p=cached.second;found=true;break;}
+            if(found){last_cache_hit=true;++cache_hits;}
+            else {
+                double tick=now();p=tune(in,nw);
+                if(tuning_cache.size()==8)tuning_cache.erase(tuning_cache.begin());
+                tuning_cache.push_back({nw,p});
+                tuning_last_ms=(now()-tick)*1000;tuning_total_ms+=tuning_last_ms;++tuning_calls;
+            }
+        }
+        run_plan(in,out,nw,p);
+    }
+    double tuning_ms() const {return tuning_total_ms;}
+    double last_tuning_ms() const {return tuning_last_ms;}
+    size_t tuning_count() const {return tuning_calls;}
+    size_t tuning_cache_hits() const {return cache_hits;}
+    bool tuning_cache_hit() const {return last_cache_hit;}
+    const std::vector<Trial>& tuning_trials() const {return trials;}
     size_t effective_tile() const {return run_tile;}
     size_t effective_workers() const {return active_workers;}
     size_t bytes() const {size_t n=0;for(auto& w:workers)n+=w.buffer.capacity()*8;return n;}
diff --git a/src/mpi/mpi_main.cpp b/src/mpi/mpi_main.cpp
index f683414b8..663accd18 100644
--- a/src/mpi/mpi_main.cpp
+++ b/src/mpi/mpi_main.cpp
@@ -362,8 +362,12 @@ int main(int argc,char** argv) {
             Json threads=Json::array();for(auto& w:pool.stats())threads.push_back({{"thread",w.id},{"cpu",w.cpu},{"tiles",w.tiles},{"elapsed_ms",w.elapsed*1000},{"buffer_bytes",w.buffer.capacity()*8}});
             local.update({{"rank",rank_id},{"hostname",hostname},{"cpu_model",cpu_model()},{"cpus",cpus},{"assigned_words",t.words},{"assigned_patterns",actual_patterns},{"assigned_tiles",t.tiles},{"completed_tasks",t.tasks},{"compute_ms",t.compute*1000},{"scatter_ms",t.scatter*1000},{"gather_ms",t.gather*1000},{"input_generation_ms",t.input*1000},{"packing_ms",t.packing*1000},{"reorder_ms",t.reorder*1000},{"broadcast_ms",t.broadcast*1000},{"wait_ms",t.wait*1000},{"scheduling_ms",t.scheduling*1000},{"elapsed_ms",elapsed*1000},{"thread_stats",threads},{"circuit_bytes",circuit.bytes()},{"local_input_bytes",buf.input.capacity()*8},{"local_output_bytes",buf.output.capacity()*8},{"thread_buffer_bytes",pool.bytes()},{"send_buffer_bytes",buf.send.capacity()*8},{"receive_buffer_bytes",buf.receive.capacity()*8},{"explicit_allocated_bytes",buf.bytes()+pool.bytes()+circuit.bytes()+(global_input.capacity()+output.capacity()+reference.capacity())*8},{"calibrated_throughput",rates[rank_id]},{"partition_weight",weights[rank_id]}});
             local["cpu_policy"]=cfg.cpu_policy;
+            local["cpu_min_gate_words"]=cfg.min_gate_words;
             local["effective_tile_words"]=pool.effective_tile();
             local["effective_workers"]=pool.effective_workers();
+            local["cpu_tuning_total_ms"]=pool.tuning_ms();
+            local["cpu_tuning_calls"]=pool.tuning_count();
+            local["cpu_tune_cache_hits"]=pool.tuning_cache_hits();
             local["assigned_words_start"]=dynamic?Json(nullptr):Json(edges[rank_id]);
             auto all=gather_json(local);
             if(!rank_id) {
@@ -383,6 +387,7 @@ int main(int argc,char** argv) {
                 row["point_to_point_api_calls_rank0"]=dynamic?t.messages:0;
                 row["telemetry_schema"]=3;
                 row["cpu_policy"]=cfg.cpu_policy;
+                row["cpu_tuning_total_ms_max_rank"]=maximum("cpu_tuning_total_ms");
                 row["input_source"]=cfg.input_file.empty()?"generated":"external-file";
                 row["verification_reference"]=cfg.reference_file.empty()?"custom-scalar":"ABC original packed output";
                 row["input_load_ms"]=input_load_ms;
```
