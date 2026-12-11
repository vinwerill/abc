#pragma once
#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

// Versioned little-endian, node-major uint64_t matrices. The same input file
// is consumed by ABC and the optimized/MPI backends, rather than matching seeds.
namespace aigbench {
inline void require_little_endian() {
    uint64_t one=1;
    if(*reinterpret_cast<unsigned char*>(&one)!=1)
        throw std::runtime_error("Word-file I/O currently requires a little-endian host");
}
inline size_t matrix_elements(uint64_t rows,uint64_t words) {
    if(words && rows>(std::numeric_limits<size_t>::max()-32)/8/words)
        throw std::runtime_error("Word matrix size overflow");
    return size_t(rows*words);
}
inline std::vector<uint64_t> read_word_file(const std::string& path,uint64_t rows,uint64_t patterns,bool output=false) {
    require_little_endian();std::ifstream in(path,std::ios::binary);
    char magic[8];uint64_t header[3]={};in.read(magic,8);in.read(reinterpret_cast<char*>(header),sizeof header);
    const std::string expected=output?"AIGOUT01":"AIGIN001";
    uint64_t words=patterns/64+(patterns%64!=0);
    if(!in || std::string(magic,8)!=expected || header[0]!=rows || header[1]!=patterns || header[2]!=words)
        throw std::runtime_error("Input/output header, dimensions or pattern count mismatch: "+path);
    size_t n=matrix_elements(rows,words);
    if(std::filesystem::file_size(path)!=32+uint64_t(n)*8)throw std::runtime_error("Wrong matrix file length: "+path);
    std::vector<uint64_t> values(n);
    if(n)in.read(reinterpret_cast<char*>(values.data()),n*8);
    if(!in)throw std::runtime_error("Cannot read word matrix: "+path);
    return values;
}
inline void write_word_file_raw(const std::string& path,uint64_t rows,uint64_t patterns,const void* data,bool output=true) {
    if(path.empty())return;
    require_little_endian();uint64_t words=patterns/64+(patterns%64!=0);
    size_t n=matrix_elements(rows,words);
    if(std::filesystem::path(path).has_parent_path())std::filesystem::create_directories(std::filesystem::path(path).parent_path());
    std::ofstream out(path,std::ios::binary);uint64_t header[3]={rows,patterns,words};
    out.write(output?"AIGOUT01":"AIGIN001",8);out.write(reinterpret_cast<char*>(header),sizeof header);
    if(n)out.write(static_cast<const char*>(data),n*8);
    if(!out)throw std::runtime_error("Cannot write matrix: "+path);
}
template<class T> inline void verify_output_words(const T* actual,size_t count,const std::vector<uint64_t>& expected,size_t words) {
    if(count!=expected.size())throw std::runtime_error("Output dimensions differ from ABC reference");
    for(size_t i=0;i<count;++i)if(uint64_t(actual[i])!=expected[i]) {
        uint64_t difference=uint64_t(actual[i])^expected[i];unsigned bit=0;
        while(!(difference&(uint64_t(1)<<bit)))++bit;
        throw std::runtime_error("ABC differential mismatch: PO="+std::to_string(i/words)+
            " pattern="+std::to_string((i%words)*64+bit)+" expected_bit="+
            std::to_string((expected[i]>>bit)&1)+" actual_bit="+std::to_string((uint64_t(actual[i])>>bit)&1));
    }
}
template<class GateType> inline void write_graph_metadata(const std::string& path,uint64_t nodes,
    const std::vector<uint32_t>& pi,const std::vector<uint32_t>& po,const std::vector<GateType>& gates) {
    if(path.empty())return;
    require_little_endian();
    if(std::filesystem::path(path).has_parent_path())std::filesystem::create_directories(std::filesystem::path(path).parent_path());
    std::ofstream out(path,std::ios::binary);uint64_t header[4]={nodes,pi.size(),po.size(),gates.size()};
    out.write("AIGMET01",8);out.write(reinterpret_cast<char*>(header),sizeof header);
    for(uint32_t id:pi)out.write(reinterpret_cast<const char*>(&id),4);
    for(uint32_t literal:po)out.write(reinterpret_cast<const char*>(&literal),4);
    for(const auto& gate:gates) {
        uint32_t fields[3]={gate.id,std::min(gate.a,gate.b),std::max(gate.a,gate.b)};
        out.write(reinterpret_cast<char*>(fields),sizeof fields);
    }
    if(!out)throw std::runtime_error("Cannot write graph metadata");
}
}
