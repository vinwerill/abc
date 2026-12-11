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
    for(auto policy:{"fixed","adaptive"})for(auto schedule:{"static","dynamic"})
    for(int groups:{1,2,4,8})for(bool recycle:{false,true}) {
        Config cfg;cfg.threads=8;cfg.tile=64;cfg.groups=groups;cfg.cpu_policy=policy;
        cfg.thread_schedule=schedule;cfg.recycle=recycle;
        Pool pool(c,cfg,cpus);
        for(int repeat=0;repeat<3;++repeat)for(size_t words:{1,17,256,2,1024,5,64}) {
            std::vector<uint64_t> in,out;generate(in,2,words,0,42);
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
            ++cases;
        }
    }
    std::cout<<cases<<" variable-size pool runs, both policies/schedules, G1/2/4/8, recycling on/off: PASS\n";
}
