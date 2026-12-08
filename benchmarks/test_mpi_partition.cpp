#include "mpi/cpu_backend.hpp"
#include <cassert>
#include <iostream>
using namespace aigbench;
int main() {
    size_t tested=0;
    for(size_t words: {size_t(0),size_t(1),size_t(2),size_t(3),size_t(63),size_t(64),size_t(65),size_t(1025),size_t(4097)})
        for(int ranks=1;ranks<=32;++ranks) {
            auto equal=equal_partition(words,ranks);
            assert(equal.front()==0 && equal.back()==words);
            for(int r=0;r<ranks;++r) assert(equal[r]<=equal[r+1]);
            for(size_t tile:{size_t(1),size_t(3),size_t(17),size_t(64)}) {
                std::vector<double> weights(ranks);
                for(int r=0;r<ranks;++r)weights[r]=1.0+(r%7)*0.37;
                auto edges=weighted_partition(words,tile,weights);
                assert(edges.front()==0 && edges.back()==words);
                for(int r=0;r<ranks;++r){assert(edges[r]<=edges[r+1]);assert(edges[r]==words || edges[r]%tile==0);}
                ++tested;
            }
        }
    for(int ranks:{1,2,3,7,16,31}) {
        size_t huge=std::numeric_limits<size_t>::max()-1;
        auto edges=equal_partition(huge,ranks);
        assert(edges.front()==0 && edges.back()==huge);
        for(int r=0;r<ranks;++r)assert(edges[r]<=edges[r+1]);
    }
    assert((weighted_partition(10,3,{1,2,3})==std::vector<size_t>{0,3,6,10}));
    std::cout << tested << " weighted partition cases and huge equal-partition cases: PASS\n";
}
