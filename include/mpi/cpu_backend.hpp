#pragma once
// Independent, tiled CPU backend. ABC MiniAIG is reused for binary AIGER I/O.
// Gate semantics/layout follow giaSimBase.c, without changing ABC/GPU code.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <immintrin.h>
#include <limits>
#include <numeric>
#include <random>
#include <pthread.h>
#include <sched.h>
#include <stdexcept>
#include <string>
#include <vector>
#include "misc/util/abc_namespaces.h"
#include "aig/miniaig/miniaig.h"

namespace aigbench {
using Clock = std::chrono::steady_clock;
inline double now() { return std::chrono::duration<double>(Clock::now().time_since_epoch()).count(); }
struct Gate { uint32_t id, a, b; };
static_assert(sizeof(Gate) == 3*sizeof(uint32_t));
struct Circuit {
    uint32_t nodes = 0, depth = 0, max_width = 0;
    std::vector<uint32_t> pi, po;
    std::vector<Gate> gates;
    size_t bytes() const { return gates.capacity()*sizeof(Gate)+(pi.capacity()+po.capacity())*4; }
};
inline Circuit read_circuit(const std::string& path) {
    std::ifstream file(path, std::ios::binary);
    std::string magic; uint64_t m,i,l,o,a;
    if (!(file >> magic >> m >> i >> l >> o >> a) || magic != "aig" || l || m != i+a)
        throw std::runtime_error("Expected normalized combinational binary AIGER: " + path);
    if (m > (uint64_t(INT32_MAX)-o-1)/2) throw std::runtime_error("Circuit exceeds MiniAIG int limits");
    Mini_Aig_t* mini = Mini_AigerRead(const_cast<char*>(path.c_str()), 0);
    if (!mini) throw std::runtime_error("Mini_AigerRead failed");
    Circuit c; c.nodes = Mini_AigNodeNum(mini);
    std::vector<uint32_t> levels(c.nodes), widths(1);
    for (uint32_t id=1; id<c.nodes; ++id) {
        if (Mini_AigNodeIsPi(mini,id)) c.pi.push_back(id);
        else if (Mini_AigNodeIsPo(mini,id)) c.po.push_back(Mini_AigNodeFanin0(mini,id));
        else {
            Gate g{id, uint32_t(Mini_AigNodeFanin0(mini,id)), uint32_t(Mini_AigNodeFanin1(mini,id))};
            if ((g.a>>1)>=id || (g.b>>1)>=id) throw std::runtime_error("Not topologically ordered");
            c.gates.push_back(g);
            uint32_t lev=levels[id]=1+std::max(levels[g.a>>1],levels[g.b>>1]);
            c.depth=std::max(c.depth,lev);
            if (widths.size()<=lev) widths.resize(lev+1);
            c.max_width=std::max(c.max_width,++widths[lev]);
        }
    }
    Mini_AigStop(mini);
    return c;
}
inline uint64_t mix(uint64_t x) {
    x+=UINT64_C(0x9e3779b97f4a7c15);
    x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
    x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
    return x^(x>>31);
}
inline uint64_t input_word(uint64_t seed, size_t pi, size_t global_word) {
    return mix(seed ^ mix(pi) ^ mix(global_word+UINT64_C(0x3141592653589793)));
}
inline void generate(std::vector<uint64_t>& in, size_t pis, size_t words, size_t start, uint64_t seed) {
    in.resize(pis*words);
    for(size_t p=0;p<pis;++p) for(size_t w=0;w<words;++w)
        in[p*words+w]=input_word(seed,p,start+w);
}
inline void mask_tail(std::vector<uint64_t>& out, size_t pos, size_t words, uint64_t patterns) {
    if (words && patterns%64) for(size_t p=0;p<pos;++p)
        out[p*words+words-1] &= (UINT64_C(1)<<(patterns%64))-1;
}
// Independent scalar oracle: no word operations for gate evaluation.
inline std::vector<uint64_t> scalar(const Circuit& c, const std::vector<uint64_t>& in, size_t words) {
    std::vector<uint64_t> out(c.po.size()*words);
    std::vector<uint8_t> v(c.nodes);
    for(size_t w=0;w<words;++w) for(unsigned b=0;b<64;++b) {
        for(size_t p=0;p<c.pi.size();++p) v[c.pi[p]]=(in[p*words+w]>>b)&1;
        for(const auto& g:c.gates) v[g.id]=(v[g.a>>1] ^ (g.a&1)) & (v[g.b>>1] ^ (g.b&1));
        for(size_t p=0;p<c.po.size();++p)
            out[p*words+w] |= uint64_t(v[c.po[p]>>1] ^ (c.po[p]&1))<<b;
    }
    return out;
}
using Kernel = void(*)(uint64_t*,const uint64_t*,const uint64_t*,size_t,uint64_t,uint64_t);
__attribute__((optimize("no-tree-vectorize"))) inline void packed(
    uint64_t* d,const uint64_t* a,const uint64_t* b,size_t n,uint64_t ca,uint64_t cb) {
    for(size_t w=0;w<n;++w) d[w]=(a[w]^ca)&(b[w]^cb);
}
template<int G> __attribute__((target("avx2"))) inline void avx(
    uint64_t* d,const uint64_t* a,const uint64_t* b,size_t n,uint64_t ca,uint64_t cb) {
    __m256i ma=_mm256_set1_epi64x(ca), mb=_mm256_set1_epi64x(cb);
    size_t w=0;
    for(;w+4*G<=n;w+=4*G) {
        __m256i va[G], vb[G];
        #pragma GCC unroll 8
        for(int g=0;g<G;++g) {
            va[g]=_mm256_xor_si256(_mm256_loadu_si256((const __m256i*)(a+w+4*g)),ma);
            vb[g]=_mm256_xor_si256(_mm256_loadu_si256((const __m256i*)(b+w+4*g)),mb);
        }
        #pragma GCC unroll 8
        for(int g=0;g<G;++g) _mm256_storeu_si256((__m256i*)(d+w+4*g),_mm256_and_si256(va[g],vb[g]));
    }
    for(;w+4<=n;w+=4) _mm256_storeu_si256((__m256i*)(d+w),_mm256_and_si256(
        _mm256_xor_si256(_mm256_loadu_si256((const __m256i*)(a+w)),ma),
        _mm256_xor_si256(_mm256_loadu_si256((const __m256i*)(b+w)),mb)));
    for(;w<n;++w) d[w]=(a[w]^ca)&(b[w]^cb);
}
inline Kernel select_kernel(const std::string& simd,int groups) {
    if(simd=="packed" || simd=="scalar") return packed;
    if(simd!="avx2" || !__builtin_cpu_supports("avx2")) throw std::runtime_error("AVX2 unavailable; use --simd packed on common-ISA cluster");
    switch(groups) { case 1:return avx<1>; case 2:return avx<2>; case 4:return avx<4>; case 8:return avx<8>; }
    throw std::runtime_error("groups must be 1,2,4,8");
}
struct Config {
    std::string circuit="i10.aig",simd="avx2",mpi_schedule="static",thread_schedule="dynamic";
    std::string input_distribution="centralized",layout="rank-major",communication="blocking";
    std::string csv,json,weights;
    std::string input_file,reference_file,output_file,metadata_file;
    std::string cpu_policy="fixed";
    uint64_t patterns=65536,seed=42;
    size_t tile=64,mpi_chunk=4,thread_chunk=1;
    int threads=1,groups=4,warmup=3,repeat=10;
    int tune_repeats=3;
    size_t min_gate_words=128U<<10;
    bool verify=false,recycle=true,metadata_reuse=true;
};
inline Config options(int argc,char** argv) {
    Config c;
    for(int i=1;i<argc;++i) {
        std::string k=argv[i];
        if(k=="--verify") { c.verify=true; continue; }
        if(i+1==argc) throw std::runtime_error("Missing option value: "+k);
        std::string v=argv[++i];
        if(k=="--circuit") c.circuit=v;
        else if(k=="--patterns") c.patterns=std::stoull(v);
        else if(k=="--threads") c.threads=std::stoi(v);
        else if(k=="--simd") c.simd=v;
        else if(k=="--groups") c.groups=std::stoi(v);
        else if(k=="--tile-words") c.tile=std::stoull(v);
        else if(k=="--mpi-schedule") c.mpi_schedule=v;
        else if(k=="--thread-schedule") c.thread_schedule=v;
        else if(k=="--mpi-chunk") c.mpi_chunk=std::stoull(v);
        else if(k=="--thread-chunk") c.thread_chunk=std::stoull(v);
        else if(k=="--input-distribution") c.input_distribution=v;
        else if(k=="--layout") c.layout=v;
        else if(k=="--communication") c.communication=v;
        else if(k=="--warmup") c.warmup=std::stoi(v);
        else if(k=="--repeat") c.repeat=std::stoi(v);
        else if(k=="--seed") c.seed=std::stoull(v);
        else if(k=="--buffer-recycling") c.recycle=std::stoi(v)!=0;
        else if(k=="--metadata-reuse") c.metadata_reuse=std::stoi(v)!=0;
        else if(k=="--weights") c.weights=v;
        else if(k=="--csv") c.csv=v;
        else if(k=="--json") c.json=v;
        else if(k=="--input-file") c.input_file=v;
        else if(k=="--reference-file") c.reference_file=v;
        else if(k=="--output-file") c.output_file=v;
        else if(k=="--metadata-file") c.metadata_file=v;
        else if(k=="--cpu-policy") c.cpu_policy=v;
        else if(k=="--cpu-tune-repeats") c.tune_repeats=std::stoi(v);
        else if(k=="--cpu-min-gate-words") c.min_gate_words=std::stoull(v);
        else throw std::runtime_error("Unknown option: "+k);
    }
    if(!c.patterns || c.patterns>(UINT64_C(1)<<34) || c.threads<1 || c.threads>1024 || !c.tile || c.tile>(1U<<20) || !c.thread_chunk || c.thread_chunk>(1U<<20) || !c.mpi_chunk || c.mpi_chunk>(1U<<20) || c.repeat<1 || c.warmup<0)
        throw std::runtime_error("Invalid sizes");
    if(c.thread_schedule!="static" && c.thread_schedule!="dynamic") throw std::runtime_error("Bad thread schedule");
    if(c.cpu_policy!="fixed" && c.cpu_policy!="adaptive" && c.cpu_policy!="autotune") throw std::runtime_error("Bad CPU policy: fixed, adaptive or autotune");
    if(c.tune_repeats<1 || c.tune_repeats>9)throw std::runtime_error("CPU tune repeats must be 1..9");
    if(!c.min_gate_words || c.min_gate_words>(1U<<30))throw std::runtime_error("CPU min gate-words must be 1..2^30");
    if(c.input_distribution!="centralized" && c.input_distribution!="distributed") throw std::runtime_error("Bad input distribution");
    if(c.layout!="rank-major" && c.layout!="per-pi") throw std::runtime_error("Supported layouts: rank-major, per-pi");
    if(c.communication!="blocking" && c.communication!="nonblocking") throw std::runtime_error("Supported communication: blocking, nonblocking (wait immediately; no overlap claim)");
    if(c.mpi_schedule!="static" && c.mpi_schedule!="weighted" && c.mpi_schedule!="hardware" && c.mpi_schedule!="dynamic" && c.mpi_schedule!="guided") throw std::runtime_error("Bad MPI schedule");
    if((c.mpi_schedule=="dynamic" || c.mpi_schedule=="guided") && (c.communication!="blocking" || c.layout!="rank-major"))
        throw std::runtime_error("Dynamic scheduling currently supports blocking rank-major task payloads only");
    if(!c.input_file.empty() && c.input_distribution!="centralized")
        throw std::runtime_error("External input file requires centralized distribution");
    if(!c.reference_file.empty())c.verify=true;
    select_kernel(c.simd,c.groups);
    return c;
}
inline std::vector<int> allowed_cpus() {
    cpu_set_t set; CPU_ZERO(&set);
    if(sched_getaffinity(0,sizeof set,&set)) throw std::runtime_error("sched_getaffinity failed");
    std::vector<int> ids;
    for(int i=0;i<CPU_SETSIZE;++i) if(CPU_ISSET(i,&set)) ids.push_back(i);
    return ids;
}
inline void bind_cpu(int cpu) {
    cpu_set_t set; CPU_ZERO(&set); CPU_SET(cpu,&set);
    if(pthread_setaffinity_np(pthread_self(),sizeof set,&set)) throw std::runtime_error("CPU binding failed");
}
struct Worker {
    pthread_t handle{}; void* pool=nullptr; int id=0,cpu=-1;
    std::vector<uint64_t> buffer;
    size_t tiles=0; double elapsed=0;
};
class Pool {
public:
    struct Plan {size_t workers,tile;};
    struct Trial {size_t words,workers,tile,batch;double median_ms;};
private:
    const Circuit& circuit; Config config; Kernel kernel;
    bool optimized;
    pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
    pthread_cond_t ready=PTHREAD_COND_INITIALIZER,done=PTHREAD_COND_INITIALIZER;
    std::vector<Worker> workers;
    bool stop=false; size_t generation=0,finished=0;
    std::atomic<size_t> next{0};
    const std::vector<uint64_t>* input=nullptr;
    std::vector<uint64_t>* output=nullptr;
    size_t words=0,tiles=0,run_tile=0,active_workers=0;
    std::vector<std::pair<size_t,Plan>> tuning_cache;
    std::vector<Trial> trials;
    double tuning_total_ms=0,tuning_last_ms=0;
    size_t tuning_calls=0,cache_hits=0;
    bool last_cache_hit=false;
    template<int G> __attribute__((target("avx2"))) void evaluate_avx(uint64_t* values,size_t n) {
        // Dispatch once per tile, allowing the per-gate AVX kernel to inline.
        for(const auto& g:circuit.gates) avx<G>(values+size_t(g.id)*n,values+size_t(g.a>>1)*n,
            values+size_t(g.b>>1)*n,n,uint64_t(0)-uint64_t(g.a&1),uint64_t(0)-uint64_t(g.b&1));
    }
    void tile(Worker& w,size_t index) {
        size_t start=index*run_tile,n=std::min(run_tile,words-start);
        w.buffer.resize(size_t(circuit.nodes)*n);
        uint64_t* values=w.buffer.data();
        std::fill(values,values+n,0);
        for(size_t p=0;p<circuit.pi.size();++p)
            std::copy_n(input->data()+p*words+start,n,values+size_t(circuit.pi[p])*n);
        if(config.simd=="scalar") {
            std::vector<uint64_t> local(circuit.pi.size()*n);
            for(size_t p=0;p<circuit.pi.size();++p) std::copy_n(input->data()+p*words+start,n,local.data()+p*n);
            auto result=scalar(circuit,local,n);
            for(size_t p=0;p<circuit.po.size();++p) std::copy_n(result.data()+p*n,n,output->data()+p*words+start);
        } else {
            if(optimized && config.simd=="avx2") {
                switch(config.groups) {
                    case 1:evaluate_avx<1>(values,n);break;
                    case 2:evaluate_avx<2>(values,n);break;
                    case 4:evaluate_avx<4>(values,n);break;
                    case 8:evaluate_avx<8>(values,n);break;
                }
            } else for(const auto& g:circuit.gates) kernel(values+size_t(g.id)*n,values+size_t(g.a>>1)*n,values+size_t(g.b>>1)*n,n,
                uint64_t(0)-uint64_t(g.a&1),uint64_t(0)-uint64_t(g.b&1));
            for(size_t p=0;p<circuit.po.size();++p) {
                uint32_t lit=circuit.po[p]; uint64_t mask=uint64_t(0)-uint64_t(lit&1);
                for(size_t k=0;k<n;++k) (*output)[p*words+start+k]=values[size_t(lit>>1)*n+k]^mask;
            }
        }
        ++w.tiles;
        if(!config.recycle) std::vector<uint64_t>().swap(w.buffer);
    }
    void execute(Worker& w) {
        double start=now();
        if(config.thread_schedule=="static") {
            size_t n=tiles/active_workers,rem=tiles%active_workers;
            size_t first=n*w.id+std::min<size_t>(w.id,rem),last=first+n+(size_t(w.id)<rem);
            for(size_t t=first;t<last;++t) tile(w,t);
        } else for(;;) {
            size_t first=next.fetch_add(config.thread_chunk);
            if(first>=tiles) break;
            for(size_t t=first;t<std::min(tiles,first+config.thread_chunk);++t) tile(w,t);
        }
        w.elapsed+=now()-start;
    }
    static void* entry(void* arg) {
        auto& w=*static_cast<Worker*>(arg); auto& p=*static_cast<Pool*>(w.pool);
        try { bind_cpu(w.cpu); } catch(...) { std::terminate(); }
        size_t seen=0;
        pthread_mutex_lock(&p.mutex);
        for(;;) {
            while(!p.stop && seen==p.generation) pthread_cond_wait(&p.ready,&p.mutex);
            if(p.stop) break;
            seen=p.generation;
            bool assigned=size_t(w.id)<p.active_workers;
            pthread_mutex_unlock(&p.mutex);
            if(assigned)p.execute(w);
            pthread_mutex_lock(&p.mutex);
            if(++p.finished==p.workers.size()-size_t(p.optimized)) pthread_cond_signal(&p.done);
        }
        pthread_mutex_unlock(&p.mutex); return nullptr;
    }
public:
    Pool(const Circuit& c,const Config& cfg,const std::vector<int>& cpus):circuit(c),config(cfg),kernel(select_kernel(cfg.simd,cfg.groups)),optimized(cfg.cpu_policy!="fixed"),workers(cfg.threads) {
        if(cpus.size()<workers.size()) throw std::runtime_error("Insufficient allowed CPUs");
        for(size_t t=0;t<workers.size();++t) {
            auto& w=workers[t];w.id=t;w.cpu=cpus[t];w.pool=this;
            if((t || (!optimized && workers.size()>1)) && pthread_create(&w.handle,nullptr,entry,&w)) throw std::runtime_error("pthread_create failed");
        }
        if(optimized || workers.size()==1)bind_cpu(workers[0].cpu);
    }
    ~Pool() {
        if(workers.size()>1) {
            pthread_mutex_lock(&mutex);stop=true;pthread_cond_broadcast(&ready);pthread_mutex_unlock(&mutex);
            for(size_t t=optimized?1:0;t<workers.size();++t) pthread_join(workers[t].handle,nullptr);
        }
        pthread_cond_destroy(&ready);pthread_cond_destroy(&done);pthread_mutex_destroy(&mutex);
    }
    void reset_stats() { for(auto& w:workers) {w.tiles=0;w.elapsed=0;} }
private:
    Plan heuristic(size_t nw) const {
        Plan p{workers.size(),config.tile};
        constexpr size_t worker_budget=2U<<20,total_budget=8U<<20;
        size_t cap=std::max<size_t>(4,worker_budget/(size_t(circuit.nodes)*8));
        size_t power=4;while(power<=cap/2)power*=2;
        p.tile=std::min(p.tile,power);
        size_t per_worker=size_t(circuit.nodes)*std::min(p.tile,nw)*8;
        size_t enough_work=std::max<size_t>(1,size_t(circuit.gates.size())*nw/config.min_gate_words);
        p.workers=std::max<size_t>(1,std::min({p.workers,enough_work,
            std::max<size_t>(1,total_budget/std::max<size_t>(1,per_worker)),(nw+p.tile-1)/p.tile}));
        return p;
    }
    void run_plan(const std::vector<uint64_t>& in,std::vector<uint64_t>& out,size_t nw,Plan p) {
        out.resize(circuit.po.size()*nw);
        if(!nw) return;
        input=&in;output=&out;words=nw;run_tile=p.tile;active_workers=p.workers;
        tiles=(nw+run_tile-1)/run_tile;
        next=0;
        if(active_workers==1) {execute(workers[0]);return;}
        pthread_mutex_lock(&mutex);finished=0;++generation;pthread_cond_broadcast(&ready);
        if(optimized) {
            pthread_mutex_unlock(&mutex);
            execute(workers[0]);
            pthread_mutex_lock(&mutex);
        }
        // Include inactive-thread acknowledgements before reusing run state.
        while(finished<workers.size()-size_t(optimized)) pthread_cond_wait(&done,&mutex);
        pthread_mutex_unlock(&mutex);
    }
    Plan tune(const std::vector<uint64_t>& in,size_t nw) {
        trials.clear();std::vector<Plan> candidates;
        auto add=[&](Plan p){
            p.tile=std::max<size_t>(1,std::min({p.tile,config.tile,nw}));
            p.workers=std::max<size_t>(1,std::min({p.workers,workers.size(),(nw+p.tile-1)/p.tile}));
            if(uint64_t(circuit.nodes)*p.tile*8*p.workers>32U*1024*1024 && p.workers>1)return;
            for(auto old:candidates)if(old.tile==p.tile && old.workers==p.workers)return;
            candidates.push_back(p);
        };
        add(heuristic(nw));
        for(size_t t:{size_t(1),size_t(2),size_t(4),workers.size()})
            for(size_t tile:{size_t(4),size_t(8),size_t(16),config.tile})add({t,tile});
        std::mt19937 rng(uint32_t(mix(nw^uint64_t(circuit.nodes))));
        std::shuffle(candidates.begin(),candidates.end(),rng);
        std::vector<uint64_t> reference,scratch;
        run_plan(in,reference,nw,{1,std::min<size_t>(8,config.tile)});
        std::vector<size_t> batches;
        std::vector<std::vector<double>> timings(candidates.size());
        for(auto p:candidates) {
            run_plan(in,scratch,nw,p); // Allocate/touch buffers before the pilot.
            double tick=now();run_plan(in,scratch,nw,p);
            double seconds=std::max(now()-tick,1e-9);
            if(scratch!=reference)throw std::runtime_error("CPU tuning candidate output mismatch");
            batches.push_back(std::max<size_t>(1,std::min<size_t>(64,size_t(.0002/seconds))));
        }
        std::vector<size_t> order(candidates.size());std::iota(order.begin(),order.end(),0);
        for(int r=0;r<config.tune_repeats;++r) {
            std::shuffle(order.begin(),order.end(),rng);
            for(size_t i:order) {
                double tick=now();
                for(size_t k=0;k<batches[i];++k)run_plan(in,scratch,nw,candidates[i]);
                timings[i].push_back((now()-tick)*1000/batches[i]);
                if(scratch!=reference)throw std::runtime_error("CPU tuning candidate output mismatch");
            }
        }
        double best=std::numeric_limits<double>::max();
        for(size_t i=0;i<candidates.size();++i) {
            auto& times=timings[i];std::sort(times.begin(),times.end());double median=times[times.size()/2];
            trials.push_back({nw,candidates[i].workers,candidates[i].tile,batches[i],median});best=std::min(best,median);
        }
        Plan selected=candidates[0];bool found=false;
        for(size_t i=0;i<candidates.size();++i)if(trials[i].median_ms<=best*1.05) {
            auto p=candidates[i];
            if(!found || p.workers<selected.workers || (p.workers==selected.workers && p.tile<selected.tile)){selected=p;found=true;}
        }
        // Free calibration buffers before the selected plan starts. VmHWM
        // still includes calibration; live buffer telemetry reflects reuse.
        for(auto& w:workers)std::vector<uint64_t>().swap(w.buffer);
        reset_stats();
        return selected;
    }
public:
    void run(const std::vector<uint64_t>& in,std::vector<uint64_t>& out,size_t nw) {
        tuning_last_ms=0;last_cache_hit=false;
        if(!nw){out.clear();run_tile=config.tile;active_workers=0;return;}
        Plan p{workers.size(),config.tile};
        if(config.cpu_policy=="adaptive")p=heuristic(nw);
        else if(config.cpu_policy=="autotune") {
            bool found=false;
            for(auto cached:tuning_cache)if(cached.first==nw){p=cached.second;found=true;break;}
            if(found){last_cache_hit=true;++cache_hits;}
            else {
                double tick=now();p=tune(in,nw);
                if(tuning_cache.size()==8)tuning_cache.erase(tuning_cache.begin());
                tuning_cache.push_back({nw,p});
                tuning_last_ms=(now()-tick)*1000;tuning_total_ms+=tuning_last_ms;++tuning_calls;
            }
        }
        run_plan(in,out,nw,p);
    }
    double tuning_ms() const {return tuning_total_ms;}
    double last_tuning_ms() const {return tuning_last_ms;}
    size_t tuning_count() const {return tuning_calls;}
    size_t tuning_cache_hits() const {return cache_hits;}
    bool tuning_cache_hit() const {return last_cache_hit;}
    const std::vector<Trial>& tuning_trials() const {return trials;}
    size_t effective_tile() const {return run_tile;}
    size_t effective_workers() const {return active_workers;}
    size_t bytes() const {size_t n=0;for(auto& w:workers)n+=w.buffer.capacity()*8;return n;}
    const std::vector<Worker>& stats() const {return workers;}
};
// Overflow-safe contiguous equal partition, including zero-work ranks.
inline std::vector<size_t> equal_partition(size_t n,int ranks) {
    std::vector<size_t> edges(ranks+1);
    for(int r=0;r<ranks;++r) edges[r+1]=edges[r]+n/ranks+(size_t(r)<n%ranks);
    return edges;
}
inline std::vector<size_t> weighted_partition(size_t words,size_t tile,const std::vector<double>& weights) {
    size_t tiles=words/tile+(words%tile!=0),ranks=weights.size();
    double sum=std::accumulate(weights.begin(),weights.end(),0.0);
    if(!(sum>0) || !std::isfinite(sum)) throw std::runtime_error("Invalid weights");
    std::vector<size_t> counts(ranks),order(ranks);std::vector<double> fractions(ranks);
    size_t assigned=0;
    for(size_t r=0;r<ranks;++r) {
        if(!(weights[r]>0) || !std::isfinite(weights[r])) throw std::runtime_error("Invalid weight");
        double desired=tiles*weights[r]/sum;counts[r]=size_t(std::floor(desired));fractions[r]=desired-counts[r];assigned+=counts[r];order[r]=r;
    }
    if(assigned>tiles || tiles-assigned>ranks) throw std::runtime_error("Weight rounding overflow");
    std::stable_sort(order.begin(),order.end(),[&](size_t a,size_t b){return fractions[a]>fractions[b];});
    for(size_t k=0;k<tiles-assigned;++k) ++counts[order[k]];
    std::vector<size_t> edges(ranks+1);size_t acc=0;
    for(size_t r=0;r<ranks;++r) {acc+=counts[r];edges[r+1]=acc>=tiles?words:acc*tile;}
    return edges;
}
}
