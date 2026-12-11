// Exercise repeated large/small runs on one Pool: idle workers must never
// execute a previous generation after its buffers have been reused.
#include "mpi/cpu_backend.hpp"
#include <iostream>
using namespace aigbench;
int main() {
    Circuit c;c.nodes=3003;c.pi={1,2};
    c.gates.push_back({3,2,4});
    for(uint32_t id=4;id<c.nodes;++id)c.gates.push_back({id,(id-1)*2,1});
    uint32_t lit=(c.nodes-1)*2;c.po={lit,lit^1,0,1,2,3,4};
    auto cpus=allowed_cpus();if(cpus.size()<8)throw std::runtime_error("Test needs 8 allowed CPUs");
    size_t cases=0;
    for(auto policy:{"fixed","adaptive","autotune"})for(auto schedule:{"static","dynamic"})
    for(int groups:{1,2,4,8})for(bool recycle:{false,true}) {
        Config cfg;cfg.threads=8;cfg.tile=64;cfg.groups=groups;cfg.cpu_policy=policy;
        cfg.thread_schedule=schedule;cfg.recycle=recycle;
        Pool pool(c,cfg,cpus);
        for(int repeat=0;repeat<3;++repeat)for(size_t words:{1,17,256,2,1024,5,64}) {
            std::vector<uint64_t> in,out;generate(in,2,words,0,42+repeat);
            pool.reset_stats();pool.run(in,out,words);
            for(size_t w=0;w<words;++w) {
                uint64_t a=in[w],b=in[words+w];
                uint64_t expected[]={a&b,~(a&b),0,~uint64_t(0),a,~a,b};
                for(size_t p=0;p<c.po.size();++p)if(out[p*words+w]!=expected[p])
                    throw std::runtime_error("Adaptive pool output mismatch");
            }
            size_t tiles=0;for(auto& worker:pool.stats())tiles+=worker.tiles;
            if(tiles!=(words+pool.effective_tile()-1)/pool.effective_tile())
                throw std::runtime_error("Missing or duplicate tiles");
            if(std::string(policy)=="autotune") {
                if(pool.tuning_count()>7 || (repeat>0 && !pool.tuning_cache_hit()))
                    throw std::runtime_error("Missing tune cache hit");
            }
            ++cases;
        }
    }
    for(size_t threshold:{size_t(131072),size_t(262144),size_t(524288)}) {
        Config cfg;cfg.threads=8;cfg.tile=64;cfg.cpu_policy="adaptive";cfg.min_gate_words=threshold;
        Pool pool(c,cfg,cpus);std::vector<uint64_t> in,out;generate(in,2,256,0,47);pool.run(in,out,256);
        size_t expected_workers=threshold==131072?4:(threshold==262144?2:1);
        if(pool.effective_workers()!=expected_workers)throw std::runtime_error("Parallel-work threshold not respected");
        for(size_t w=0;w<256;++w)if(out[w]!=(in[w]&in[256+w]))throw std::runtime_error("Threshold output mismatch");
    }
    {
        Config cfg;cfg.threads=8;cfg.tile=64;cfg.cpu_policy="autotune";Pool pool(c,cfg,cpus);
        std::vector<uint64_t> in,out;
        for(size_t n=1;n<=9;++n){generate(in,2,n,0,51);pool.run(in,out,n);}
        generate(in,2,1,0,52);pool.run(in,out,1);
        if(pool.tuning_count()!=10 || pool.tuning_cache_hit())throw std::runtime_error("FIFO tune eviction failed");
        generate(in,2,1,0,53);pool.run(in,out,1);
        if(!pool.tuning_cache_hit() || out[0]!=(in[0]&in[1]))throw std::runtime_error("Cached plan reused stale input/output");
    }
    std::cout<<cases<<" variable-size pool runs, all policies/schedules, G1/2/4/8, recycling on/off: PASS\n";
    std::cout<<"Threshold controls, bounded FIFO tune cache and changed input: PASS\n";
}
