# CPU adaptive 實際修改差異

此差異在清理實驗輸出前保存，保留本次修改前後的原始碼變更紀錄；不含原始量測資料。

```diff
--- before/include/mpi/cpu_backend.hpp
+++ after/include/mpi/cpu_backend.hpp
@@ -120,6 +120,7 @@
     std::string input_distribution="centralized",layout="rank-major",communication="blocking";
     std::string csv,json,weights;
     std::string input_file,reference_file,output_file,metadata_file;
+    std::string cpu_policy="fixed";
     uint64_t patterns=65536,seed=42;
     size_t tile=64,mpi_chunk=4,thread_chunk=1;
     int threads=1,groups=4,warmup=3,repeat=10;
@@ -157,11 +158,13 @@
         else if(k=="--reference-file") c.reference_file=v;
         else if(k=="--output-file") c.output_file=v;
         else if(k=="--metadata-file") c.metadata_file=v;
+        else if(k=="--cpu-policy") c.cpu_policy=v;
         else throw std::runtime_error("Unknown option: "+k);
     }
     if(!c.patterns || c.patterns>(UINT64_C(1)<<34) || c.threads<1 || c.threads>1024 || !c.tile || c.tile>(1U<<20) || !c.thread_chunk || c.thread_chunk>(1U<<20) || !c.mpi_chunk || c.mpi_chunk>(1U<<20) || c.repeat<1 || c.warmup<0)
         throw std::runtime_error("Invalid sizes");
     if(c.thread_schedule!="static" && c.thread_schedule!="dynamic") throw std::runtime_error("Bad thread schedule");
+    if(c.cpu_policy!="fixed" && c.cpu_policy!="adaptive") throw std::runtime_error("Bad CPU policy: fixed or adaptive");
     if(c.input_distribution!="centralized" && c.input_distribution!="distributed") throw std::runtime_error("Bad input distribution");
     if(c.layout!="rank-major" && c.layout!="per-pi") throw std::runtime_error("Supported layouts: rank-major, per-pi");
     if(c.communication!="blocking" && c.communication!="nonblocking") throw std::runtime_error("Supported communication: blocking, nonblocking (wait immediately; no overlap claim)");
@@ -192,6 +195,7 @@
 };
 class Pool {
     const Circuit& circuit; Config config; Kernel kernel;
+    bool optimized;
     pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
     pthread_cond_t ready=PTHREAD_COND_INITIALIZER,done=PTHREAD_COND_INITIALIZER;
     std::vector<Worker> workers;
@@ -199,9 +203,14 @@
     std::atomic<size_t> next{0};
     const std::vector<uint64_t>* input=nullptr;
     std::vector<uint64_t>* output=nullptr;
-    size_t words=0,tiles=0;
+    size_t words=0,tiles=0,run_tile=0,active_workers=0;
+    template<int G> __attribute__((target("avx2"))) void evaluate_avx(uint64_t* values,size_t n) {
+        // Dispatch once per tile, allowing the per-gate AVX kernel to inline.
+        for(const auto& g:circuit.gates) avx<G>(values+size_t(g.id)*n,values+size_t(g.a>>1)*n,
+            values+size_t(g.b>>1)*n,n,uint64_t(0)-uint64_t(g.a&1),uint64_t(0)-uint64_t(g.b&1));
+    }
     void tile(Worker& w,size_t index) {
-        size_t start=index*config.tile,n=std::min(config.tile,words-start);
+        size_t start=index*run_tile,n=std::min(run_tile,words-start);
         w.buffer.resize(size_t(circuit.nodes)*n);
         uint64_t* values=w.buffer.data();
         std::fill(values,values+n,0);
@@ -213,7 +222,14 @@
             auto result=scalar(circuit,local,n);
             for(size_t p=0;p<circuit.po.size();++p) std::copy_n(result.data()+p*n,n,output->data()+p*words+start);
         } else {
-            for(const auto& g:circuit.gates) kernel(values+size_t(g.id)*n,values+size_t(g.a>>1)*n,values+size_t(g.b>>1)*n,n,
+            if(optimized && config.simd=="avx2") {
+                switch(config.groups) {
+                    case 1:evaluate_avx<1>(values,n);break;
+                    case 2:evaluate_avx<2>(values,n);break;
+                    case 4:evaluate_avx<4>(values,n);break;
+                    case 8:evaluate_avx<8>(values,n);break;
+                }
+            } else for(const auto& g:circuit.gates) kernel(values+size_t(g.id)*n,values+size_t(g.a>>1)*n,values+size_t(g.b>>1)*n,n,
                 uint64_t(0)-uint64_t(g.a&1),uint64_t(0)-uint64_t(g.b&1));
             for(size_t p=0;p<circuit.po.size();++p) {
                 uint32_t lit=circuit.po[p]; uint64_t mask=uint64_t(0)-uint64_t(lit&1);
@@ -226,7 +242,7 @@
     void execute(Worker& w) {
         double start=now();
         if(config.thread_schedule=="static") {
-            size_t n=tiles/workers.size(),rem=tiles%workers.size();
+            size_t n=tiles/active_workers,rem=tiles%active_workers;
             size_t first=n*w.id+std::min<size_t>(w.id,rem),last=first+n+(size_t(w.id)<rem);
             for(size_t t=first;t<last;++t) tile(w,t);
         } else for(;;) {
@@ -244,26 +260,28 @@
         for(;;) {
             while(!p.stop && seen==p.generation) pthread_cond_wait(&p.ready,&p.mutex);
             if(p.stop) break;
-            seen=p.generation; pthread_mutex_unlock(&p.mutex);
-            p.execute(w);
+            seen=p.generation;
+            bool assigned=size_t(w.id)<p.active_workers;
+            pthread_mutex_unlock(&p.mutex);
+            if(assigned)p.execute(w);
             pthread_mutex_lock(&p.mutex);
-            if(++p.finished==p.workers.size()) pthread_cond_signal(&p.done);
+            if(++p.finished==p.workers.size()-size_t(p.optimized)) pthread_cond_signal(&p.done);
         }
         pthread_mutex_unlock(&p.mutex); return nullptr;
     }
 public:
-    Pool(const Circuit& c,const Config& cfg,const std::vector<int>& cpus):circuit(c),config(cfg),kernel(select_kernel(cfg.simd,cfg.groups)),workers(cfg.threads) {
+    Pool(const Circuit& c,const Config& cfg,const std::vector<int>& cpus):circuit(c),config(cfg),kernel(select_kernel(cfg.simd,cfg.groups)),optimized(cfg.cpu_policy=="adaptive"),workers(cfg.threads) {
         if(cpus.size()<workers.size()) throw std::runtime_error("Insufficient allowed CPUs");
         for(size_t t=0;t<workers.size();++t) {
             auto& w=workers[t];w.id=t;w.cpu=cpus[t];w.pool=this;
-            if(workers.size()>1 && pthread_create(&w.handle,nullptr,entry,&w)) throw std::runtime_error("pthread_create failed");
-        }
-        if(workers.size()==1) bind_cpu(workers[0].cpu);
+            if((t || (!optimized && workers.size()>1)) && pthread_create(&w.handle,nullptr,entry,&w)) throw std::runtime_error("pthread_create failed");
+        }
+        if(optimized || workers.size()==1)bind_cpu(workers[0].cpu);
     }
     ~Pool() {
         if(workers.size()>1) {
             pthread_mutex_lock(&mutex);stop=true;pthread_cond_broadcast(&ready);pthread_mutex_unlock(&mutex);
-            for(auto& w:workers) pthread_join(w.handle,nullptr);
+            for(size_t t=optimized?1:0;t<workers.size();++t) pthread_join(workers[t].handle,nullptr);
         }
         pthread_cond_destroy(&ready);pthread_cond_destroy(&done);pthread_mutex_destroy(&mutex);
     }
@@ -271,13 +289,35 @@
     void run(const std::vector<uint64_t>& in,std::vector<uint64_t>& out,size_t nw) {
         out.resize(circuit.po.size()*nw);
         if(!nw) return;
-        input=&in;output=&out;words=nw;tiles=(nw+config.tile-1)/config.tile;
+        input=&in;output=&out;words=nw;run_tile=config.tile;active_workers=workers.size();
+        if(optimized) {
+            // Conservative working-set budgets, not claims about physical caches.
+            // User tile/threads remain upper bounds; policy is explicit/opt-in.
+            constexpr size_t worker_budget=2U<<20,total_budget=8U<<20;
+            size_t cap=std::max<size_t>(4,worker_budget/(size_t(circuit.nodes)*8));
+            size_t power=4;while(power<=cap/2)power*=2;
+            run_tile=std::min(run_tile,power);
+            size_t per_worker=size_t(circuit.nodes)*std::min(run_tile,words)*8;
+            size_t enough_work=std::max<size_t>(1,size_t(circuit.gates.size())*words/(128U<<10));
+            active_workers=std::max<size_t>(1,std::min({active_workers,enough_work,
+                std::max<size_t>(1,total_budget/std::max<size_t>(1,per_worker))}));
+        }
+        tiles=(nw+run_tile-1)/run_tile;
+        if(optimized)active_workers=std::min(active_workers,tiles);
         next=0;
-        if(workers.size()==1) {execute(workers[0]);return;}
+        if(active_workers==1) {execute(workers[0]);return;}
         pthread_mutex_lock(&mutex);finished=0;++generation;pthread_cond_broadcast(&ready);
-        while(finished<workers.size()) pthread_cond_wait(&done,&mutex);
+        if(optimized) {
+            pthread_mutex_unlock(&mutex);
+            execute(workers[0]);
+            pthread_mutex_lock(&mutex);
+        }
+        // Include inactive-thread acknowledgements before reusing run state.
+        while(finished<workers.size()-size_t(optimized)) pthread_cond_wait(&done,&mutex);
         pthread_mutex_unlock(&mutex);
     }
+    size_t effective_tile() const {return run_tile;}
+    size_t effective_workers() const {return active_workers;}
     size_t bytes() const {size_t n=0;for(auto& w:workers)n+=w.buffer.capacity()*8;return n;}
     const std::vector<Worker>& stats() const {return workers;}
 };
--- before/benchmarks/compare_worker.cpp
+++ after/benchmarks/compare_worker.cpp
@@ -196,11 +196,14 @@
                     {"correctness","PASS"},{"verification_reference",cfg.reference_file.empty()?"ABC reference self-consistency":"ABC original packed output"},
                     {"actual_busy_threads",busy},{"thread_buffer_bytes",thread_bytes},{"thread_stats",threads},{"timing_scope","loaded inputs -> simulator API -> packed output and tail mask; validation/I/O excluded"}});
                 row["cpu_user_ms"]=cpu_user_ms;row["cpu_system_ms"]=cpu_system_ms;
+                row["cpu_policy"]=cfg.cpu_policy;
+                row["effective_tile_words"]=pool?pool->effective_tile():cfg.tile;
+                row["effective_workers"]=pool?pool->effective_workers():1;
                 row["graph_loader"]=engine=="current"?"ABC Mini_AigerRead":"independent binary AIGER decode + ABC Gia_ManAppend constructors, no simplification";
                 row["effective_cpu_cores"]=(cpu_user_ms+cpu_system_ms)/total_ms;
                 row["cpu_utilization_percent"]=(cpu_user_ms+cpu_system_ms)/total_ms/cfg.threads*100;
                 row["estimated_intermediate_peak_bytes"]=engine=="abc-packed"?uint64_t(node_count)*words*8:
-                    (engine=="abc-scalar"?uint64_t(node_count):uint64_t(node_count)*std::min(words,cfg.tile)*cfg.threads*8);
+                    (engine=="abc-scalar"?uint64_t(node_count):uint64_t(node_count)*std::min(words,pool->effective_tile())*pool->effective_workers()*8);
                 write_json(cfg.json,row);
             }
             if(repeat==cfg.repeat-1)write_word_file_raw(cfg.output_file,pos,cfg.patterns,values);
--- before/src/mpi/mpi_main.cpp
+++ after/src/mpi/mpi_main.cpp
@@ -360,6 +360,9 @@
             if(!dynamic && words && edges[rank_id+1]==words && t.words && cfg.patterns%64)actual_patterns-=64-cfg.patterns%64;
             Json threads=Json::array();for(auto& w:pool.stats())threads.push_back({{"thread",w.id},{"cpu",w.cpu},{"tiles",w.tiles},{"elapsed_ms",w.elapsed*1000},{"buffer_bytes",w.buffer.capacity()*8}});
             local.update({{"rank",rank_id},{"hostname",hostname},{"cpu_model",cpu_model()},{"cpus",cpus},{"assigned_words",t.words},{"assigned_patterns",actual_patterns},{"assigned_tiles",t.tiles},{"completed_tasks",t.tasks},{"compute_ms",t.compute*1000},{"scatter_ms",t.scatter*1000},{"gather_ms",t.gather*1000},{"input_generation_ms",t.input*1000},{"packing_ms",t.packing*1000},{"reorder_ms",t.reorder*1000},{"broadcast_ms",t.broadcast*1000},{"wait_ms",t.wait*1000},{"scheduling_ms",t.scheduling*1000},{"elapsed_ms",elapsed*1000},{"thread_stats",threads},{"circuit_bytes",circuit.bytes()},{"local_input_bytes",buf.input.capacity()*8},{"local_output_bytes",buf.output.capacity()*8},{"thread_buffer_bytes",pool.bytes()},{"send_buffer_bytes",buf.send.capacity()*8},{"receive_buffer_bytes",buf.receive.capacity()*8},{"explicit_allocated_bytes",buf.bytes()+pool.bytes()+circuit.bytes()+(global_input.capacity()+output.capacity()+reference.capacity())*8},{"calibrated_throughput",rates[rank_id]},{"partition_weight",weights[rank_id]}});
+            local["cpu_policy"]=cfg.cpu_policy;
+            local["effective_tile_words"]=pool.effective_tile();
+            local["effective_workers"]=pool.effective_workers();
             local["assigned_words_start"]=dynamic?Json(nullptr):Json(edges[rank_id]);
             auto all=gather_json(local);
             if(!rank_id) {
@@ -378,6 +381,7 @@
                 row["communication_ratio_note"]="Critical-rank MPI API time including wait/idle, not network transfer alone. Stage maxima cannot be summed for wall time; nonblocking waits immediately, no overlap claim.";
                 row["point_to_point_api_calls_rank0"]=dynamic?t.messages:0;
                 row["telemetry_schema"]=3;
+                row["cpu_policy"]=cfg.cpu_policy;
                 row["configured_compute_workers"]=row["active_compute_workers"];
                 size_t busy_threads=0;for(auto& r:all)for(auto& thread:r["thread_stats"])if(thread["tiles"].get<size_t>())++busy_threads;
                 row["active_compute_workers"]=busy_threads;
```
