// Calls unmodified ABC simulator functions and the current Pool on identical
// input files. One invocation profiles one engine, so their RSS do not mix.
#include "mpi/cpu_backend.hpp"
#include "mpi/benchmark_io.hpp"
#include "aig/gia/gia.h"
#include <nlohmann/json.hpp>
#include <sys/resource.h>
#include <unistd.h>
#include <memory>
#include <iostream>
#include <sstream>
extern "C" Vec_Int_t* Gia_ManSimSimulateOne(Gia_Man_t*,Vec_Int_t*);
using namespace aigbench;
using Json=nlohmann::json;

static Json memory_stats() {
    struct rusage usage{};getrusage(RUSAGE_SELF,&usage);
    Json result={{"peak_rss_mib",usage.ru_maxrss/1024.0},{"rusage_peak_rss_mib",usage.ru_maxrss/1024.0},{"rss_peak_source","getrusage-fallback"},{"current_rss_mib",0.0},{"pss_mib",nullptr}};
    std::string line;std::ifstream status("/proc/self/status");
    while(std::getline(status,line)) {
        if(line.rfind("VmRSS:",0)==0)result["current_rss_mib"]=std::stod(line.substr(6))/1024;
        if(line.rfind("VmHWM:",0)==0){result["peak_rss_mib"]=std::stod(line.substr(6))/1024;result["rss_peak_source"]="proc-status-VmHWM";}
    }
    std::ifstream rollup("/proc/self/smaps_rollup");
    while(std::getline(rollup,line))if(line.rfind("Pss:",0)==0)result["pss_mib"]=std::stod(line.substr(4))/1024;
    return result;
}
static uint64_t available_memory() {
    std::ifstream in("/proc/meminfo");std::string line;
    while(std::getline(in,line))if(line.rfind("MemAvailable:",0)==0)return std::stoull(line.substr(13))*1024;
    throw std::runtime_error("Cannot read MemAvailable");
}
static void write_json(const std::string& path,const Json& row) {
    if(path.empty()){std::cout<<row.dump()<<std::endl;return;}
    if(std::filesystem::path(path).has_parent_path())std::filesystem::create_directories(std::filesystem::path(path).parent_path());
    std::ofstream out(path,std::ios::app);out<<row.dump()<<'\n';
    if(!out)throw std::runtime_error("Cannot append result JSONL");
}
static uint64_t output_hash(const uint64_t* values,size_t count) {
    uint64_t hash=0;for(size_t k=0;k<count;++k)hash^=mix(values[k]^mix(k));return hash;
}
static Gia_Man_t* load_reference_graph(const std::string& path) {
    // Gia_AigerRead(...,fGiaSimple=1,...) still constant-folds HashAnd before
    // checking fGiaSimple. Decode independently and use ABC's original append
    // constructors so both engines retain exactly the file's nodes/literals.
    std::ifstream in(path,std::ios::binary);std::string line,magic,extra;
    if(!std::getline(in,line))throw std::runtime_error("Missing AIGER header");
    std::istringstream head(line);uint64_t m=0,pi=0,latches=0,po=0,ands=0;
    if(!(head>>magic>>m>>pi>>latches>>po>>ands) || (head>>extra) || magic!="aig" || latches || m!=pi+ands ||
       m>(uint64_t(INT32_MAX)-po-1)/2)throw std::runtime_error("Reference loader requires normalized combinational binary AIGER");
    std::vector<uint32_t> outputs;
    for(uint64_t i=0;i<po;++i) {
        if(!std::getline(in,line))throw std::runtime_error("Truncated AIGER outputs");
        size_t used=0;uint64_t literal=std::stoull(line,&used);
        if(used!=line.size() || literal>2*m+1)throw std::runtime_error("Bad output literal");
        outputs.push_back(literal);
    }
    Gia_Man_t* gia=Gia_ManStart(1+pi+po+ands);gia->fGiaSimple=1;
    for(uint64_t i=0;i<pi;++i)Gia_ManAppendCi(gia);
    auto delta=[&]() {
        uint32_t value=0;unsigned shift=0;
        for(;;) {
            int byte=in.get();if(byte==EOF || shift>28)throw std::runtime_error("Truncated/oversized AIGER delta");
            if(shift==28 && (byte&0x7f)>15)throw std::runtime_error("AIGER delta overflow");
            value|=uint32_t(byte&0x7f)<<shift;
            if(!(byte&0x80))return value;
            shift+=7;
        }
    };
    try {
        for(uint64_t i=0;i<ands;++i) {
            uint32_t lhs=2*(pi+i+1),d1=delta();
            if(d1>lhs)throw std::runtime_error("Invalid first fanin delta");
            uint32_t high=lhs-d1,d2=delta();
            if(d2>high || (high>>1)>=lhs/2)throw std::runtime_error("Invalid/non-topological fanin");
            Gia_ManAppendAnd(gia,high-d2,high);
        }
        for(uint32_t literal:outputs)Gia_ManAppendCo(gia,literal);
    } catch(...) {Gia_ManStop(gia);throw;}
    return gia;
}
int main(int argc,char** argv) {
    try {
        double process_start=now();std::string engine="abc-packed";size_t limit_mib=1024;
        std::vector<char*> args{argv[0]};
        for(int i=1;i<argc;++i) {
            std::string key=argv[i];
            if(key=="--engine" || key=="--memory-limit-mib") {
                if(i+1==argc)throw std::runtime_error("Missing engine/memory limit value");
                if(key=="--engine")engine=argv[++i];else limit_mib=std::stoull(argv[++i]);
            } else args.push_back(argv[i]);
        }
        if(engine!="abc-packed" && engine!="abc-scalar" && engine!="current")throw std::runtime_error("Engine must be abc-packed, abc-scalar or current");
        Config cfg=options(args.size(),args.data());
        if(cfg.input_file.empty())throw std::runtime_error("Comparison requires --input-file");
        if(cfg.mpi_schedule!="static")throw std::runtime_error("Use benchmark_mpi for MPI scheduling");
        if(engine!="current" && cfg.threads!=1)throw std::runtime_error("Original ABC APIs are single-threaded");
        auto cpus=allowed_cpus();if(size_t(cfg.threads)>cpus.size())throw std::runtime_error("Insufficient allowed CPUs");
        cpus.resize(cfg.threads);bind_cpu(cpus.front());
        Circuit circuit;Gia_Man_t* gia=nullptr;
        double start=now();
        if(engine=="current")circuit=read_circuit(cfg.circuit);
        else {
            gia=load_reference_graph(cfg.circuit);
            if(!gia || Gia_ManRegNum(gia))throw std::runtime_error("ABC could not read a combinational AIG");
            circuit.nodes=Gia_ManObjNum(gia);
            Gia_Obj_t* object;int i;
            Gia_ManForEachPi(gia,object,i)circuit.pi.push_back(Gia_ObjId(gia,object));
            Gia_ManForEachPo(gia,object,i)circuit.po.push_back(Gia_ObjFaninLit0p(gia,object));
            std::vector<uint32_t> levels(circuit.nodes),widths(1);
            Gia_ManForEachAnd(gia,object,i) {
                uint32_t id=Gia_ObjId(gia,object);
                Gate g{id,uint32_t(Gia_ObjFaninLit0p(gia,object)),uint32_t(Gia_ObjFaninLit1p(gia,object))};
                circuit.gates.push_back(g);
                uint32_t level=levels[id]=1+std::max(levels[g.a>>1],levels[g.b>>1]);
                circuit.depth=std::max(circuit.depth,level);
                if(widths.size()<=level)widths.resize(level+1);
                circuit.max_width=std::max(circuit.max_width,++widths[level]);
            }
        }
        double parse_ms=(now()-start)*1000;
        if(circuit.pi.empty() || circuit.po.empty())throw std::runtime_error("Comparison currently requires at least one PI and PO");
        write_graph_metadata(cfg.metadata_file,circuit.nodes,circuit.pi,circuit.po,circuit.gates);
        const size_t pis=circuit.pi.size(),pos=circuit.po.size(),words=cfg.patterns/64+(cfg.patterns%64!=0);
        uint64_t estimate=64*1024*1024+uint64_t(pis+3*pos)*words*8+circuit.bytes();
        if(engine=="abc-packed")estimate+=uint64_t(circuit.nodes)*words*8;
        else if(engine=="abc-scalar")estimate+=uint64_t(pis+pos)*cfg.patterns*4;
        else estimate+=uint64_t(circuit.nodes)*std::min(words,cfg.tile)*cfg.threads*8;
        if(estimate>uint64_t(limit_mib)*1024*1024 || estimate>available_memory()/100*65)
            throw std::runtime_error("Estimated comparison buffers exceed memory budget");
        if(engine!="current" && (matrix_elements(pis,words)>INT32_MAX || matrix_elements(pos,words)>INT32_MAX || uint64_t(circuit.nodes)*words>INT32_MAX))
            throw std::runtime_error("Original ABC Vec_Wrd int-size limit exceeded");
        if(engine=="abc-scalar" && (uint64_t(pis)*cfg.patterns>INT32_MAX || uint64_t(pos)*cfg.patterns>INT32_MAX))
            throw std::runtime_error("Original scalar Vec_Int int-size limit exceeded");
        start=now();auto input=read_word_file(cfg.input_file,pis,cfg.patterns);double input_load_ms=(now()-start)*1000;
        std::vector<uint64_t> reference;
        start=now();if(!cfg.reference_file.empty())reference=read_word_file(cfg.reference_file,pos,cfg.patterns,true);
        double reference_load_ms=(now()-start)*1000;
        Vec_Wrd_t* abc_input=nullptr;Vec_Int_t* scalar_input=nullptr;
        start=now();
        if(engine=="abc-packed") {
            abc_input=Vec_WrdStart(input.size());std::copy(input.begin(),input.end(),Vec_WrdArray(abc_input));
            std::vector<uint64_t>().swap(input);
        } else if(engine=="abc-scalar") {
            scalar_input=Vec_IntAlloc(pis*cfg.patterns);
            for(uint64_t p=0;p<cfg.patterns;++p)for(size_t i=0;i<pis;++i)Vec_IntPush(scalar_input,(input[i*words+p/64]>>(p%64))&1);
            std::vector<uint64_t>().swap(input);
        }
        double input_adaptation_ms=(now()-start)*1000;
        std::unique_ptr<Pool> pool;
        if(engine=="current")pool=std::make_unique<Pool>(circuit,cfg,cpus);
        // GIA holds its own circuit. Do not retain a second gate-array copy in
        // the original-engine process during profiling.
        const size_t gate_count=circuit.gates.size(),node_count=circuit.nodes;
        if(engine!="current")std::vector<Gate>().swap(circuit.gates);
        std::vector<uint64_t> current_output;
        bool reference_ready=!cfg.reference_file.empty();
        double setup_ms=(now()-process_start)*1000;
        double first_request_ms=0;
        for(int repeat=-cfg.warmup;repeat<cfg.repeat;++repeat) {
            Vec_Wrd_t* original_output=nullptr;Vec_Int_t* scalar_output=nullptr;
            if(pool)pool->reset_stats();
            struct rusage before{},after{};getrusage(RUSAGE_SELF,&before);
            start=now();double api_start=start;
            if(engine=="abc-packed")original_output=Gia_ManSimPatSimOut(gia,abc_input,1);
            else if(engine=="abc-scalar")scalar_output=Gia_ManSimSimulateOne(gia,scalar_input);
            else pool->run(input,current_output,words);
            double compute_ms=(now()-api_start)*1000;
            double processing_start=now();
            if(scalar_output) {
                current_output.assign(pos*words,0);
                for(uint64_t p=0;p<cfg.patterns;++p)for(size_t o=0;o<pos;++o)
                    current_output[o*words+p/64]|=uint64_t(Vec_IntEntry(scalar_output,p*pos+o))<<(p%64);
            }
            uint64_t* values=original_output?Vec_WrdArray(original_output):current_output.data();
            size_t count=original_output?Vec_WrdSize(original_output):current_output.size();
            if(cfg.patterns%64)for(size_t o=0;o<pos;++o)values[o*words+words-1]&=(uint64_t(1)<<(cfg.patterns%64))-1;
            double output_processing_ms=(now()-processing_start)*1000;
            double total_ms=(now()-start)*1000;
            if(repeat==-cfg.warmup)first_request_ms=total_ms;
            getrusage(RUSAGE_SELF,&after);
            auto milliseconds=[](timeval value){return value.tv_sec*1000.0+value.tv_usec/1000.0;};
            double cpu_user_ms=milliseconds(after.ru_utime)-milliseconds(before.ru_utime);
            double cpu_system_ms=milliseconds(after.ru_stime)-milliseconds(before.ru_stime);
            double verify_start=now();
            if(!reference_ready){reference.assign(values,values+count);reference_ready=true;}
            else verify_output_words(values,count,reference,words);
            double verification_ms=(now()-verify_start)*1000;
            if(repeat>=0) {
                Json row=memory_stats();Json threads=Json::array();size_t busy=1,thread_bytes=0;
                if(pool){busy=0;for(const auto& worker:pool->stats()){busy+=worker.tiles>0;thread_bytes+=worker.buffer.capacity()*8;threads.push_back({{"thread",worker.id},{"cpu",worker.cpu},{"tiles",worker.tiles},{"elapsed_ms",worker.elapsed*1000},{"buffer_bytes",worker.buffer.capacity()*8}});}}
                row.update({{"engine",engine},{"circuit",cfg.circuit},{"patterns",cfg.patterns},{"seed",cfg.seed},{"threads",cfg.threads},{"cpus",cpus},
                    {"pi_count",pis},{"po_count",pos},{"node_count",node_count},{"gate_count",gate_count},{"depth",circuit.depth},{"max_level_width",circuit.max_width},
                    {"simd",cfg.simd},{"groups",cfg.groups},{"tile_words",cfg.tile},{"thread_schedule",cfg.thread_schedule},{"thread_chunk",cfg.thread_chunk},
                    {"buffer_recycling",cfg.recycle},{"warmup",cfg.warmup},{"repeats",cfg.repeat},{"repeat_id",repeat},{"compute_ms",compute_ms},{"output_processing_ms",output_processing_ms},{"total_ms",total_ms},
                    {"verification_ms",verification_ms},{"parse_ms",parse_ms},{"input_load_ms",input_load_ms},{"input_adaptation_ms",input_adaptation_ms},{"reference_load_ms",reference_load_ms},{"setup_ms",setup_ms},
                    {"throughput",cfg.patterns/(total_ms/1000)},{"geps",double(gate_count)*cfg.patterns/(total_ms/1000)},{"output_hash",output_hash(values,count)},
                    {"correctness","PASS"},{"verification_reference",cfg.reference_file.empty()?"ABC reference self-consistency":"ABC original packed output"},
                    {"actual_busy_threads",busy},{"thread_buffer_bytes",thread_bytes},{"thread_stats",threads},{"timing_scope","loaded inputs -> simulator API -> packed output and tail mask; validation/I/O excluded"}});
                row["cpu_user_ms"]=cpu_user_ms;row["cpu_system_ms"]=cpu_system_ms;
                row["cpu_policy"]=cfg.cpu_policy;
                row["cpu_min_gate_words"]=cfg.min_gate_words;
                row["effective_tile_words"]=pool?pool->effective_tile():cfg.tile;
                row["effective_workers"]=pool?pool->effective_workers():1;
                row["cpu_tuning_total_ms"]=pool?pool->tuning_ms():0;
                row["first_request_ms"]=first_request_ms;
                row["cpu_tuning_last_ms"]=pool?pool->last_tuning_ms():0;
                row["cpu_tuning_calls"]=pool?pool->tuning_count():0;
                row["cpu_tune_cache_hits"]=pool?pool->tuning_cache_hits():0;
                row["cpu_tune_cache_hit"]=pool?pool->tuning_cache_hit():false;
                if(pool && repeat==0) {
                    row["cpu_tuning_trials"]=Json::array();
                    for(auto trial:pool->tuning_trials())row["cpu_tuning_trials"].push_back({
                        {"words",trial.words},{"workers",trial.workers},{"tile_words",trial.tile},
                        {"batch",trial.batch},{"median_ms",trial.median_ms}});
                }
                row["graph_loader"]=engine=="current"?"ABC Mini_AigerRead":"independent binary AIGER decode + ABC Gia_ManAppend constructors, no simplification";
                row["effective_cpu_cores"]=(cpu_user_ms+cpu_system_ms)/total_ms;
                row["cpu_utilization_percent"]=(cpu_user_ms+cpu_system_ms)/total_ms/cfg.threads*100;
                row["estimated_intermediate_peak_bytes"]=engine=="abc-packed"?uint64_t(node_count)*words*8:
                    (engine=="abc-scalar"?uint64_t(node_count):uint64_t(node_count)*std::min(words,pool->effective_tile())*pool->effective_workers()*8);
                write_json(cfg.json,row);
            }
            if(repeat==cfg.repeat-1)write_word_file_raw(cfg.output_file,pos,cfg.patterns,values);
            if(original_output)Vec_WrdFree(original_output);
            if(scalar_output)Vec_IntFree(scalar_output);
        }
        if(abc_input)Vec_WrdFree(abc_input);if(scalar_input)Vec_IntFree(scalar_input);
        if(gia)Gia_ManStop(gia);
        return 0;
    } catch(const std::exception& error) {std::cerr<<error.what()<<std::endl;return 1;}
}
