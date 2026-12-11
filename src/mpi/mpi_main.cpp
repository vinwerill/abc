#include "mpi/cpu_backend.hpp"
#include "mpi/benchmark_io.hpp"
#include <nlohmann/json.hpp>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <sys/resource.h>
#include <unistd.h>
#ifndef CPU_ONLY
#include <mpi.h>
#endif
using namespace aigbench;
using Json=nlohmann::json;
namespace fs=std::filesystem;
int rank_id=0,world=1;
double wall() {
#ifndef CPU_ONLY
    return MPI_Wtime();
#else
    return now();
#endif
}
void barrier() {
#ifndef CPU_ONLY
    MPI_Barrier(MPI_COMM_WORLD);
#endif
}
double max_time(double x) {
#ifndef CPU_ONLY
    double result;MPI_Allreduce(&x,&result,1,MPI_DOUBLE,MPI_MAX,MPI_COMM_WORLD);return result;
#else
    return x;
#endif
}
std::string env(const char* name) {const char* s=getenv(name);return s?s:"";}
std::string cpu_model() {
    std::ifstream in("/proc/cpuinfo");std::string s;
    while(std::getline(in,s)) if(s.rfind("model name",0)==0)return s.substr(s.find(':')+2);
    return "unknown";
}
Json memory() {
    struct rusage ru{};getrusage(RUSAGE_SELF,&ru);
    Json j={{"peak_rss_mib",ru.ru_maxrss/1024.0},{"rusage_peak_rss_mib",ru.ru_maxrss/1024.0},{"rss_peak_source","getrusage"},{"current_rss_mib",0.0},{"pss_mib",nullptr}};
    std::ifstream status("/proc/self/status");std::string line;
    while(std::getline(status,line)) {
        if(line.rfind("VmRSS:",0)==0)j["current_rss_mib"]=std::stod(line.substr(6))/1024;
        if(line.rfind("VmHWM:",0)==0){j["peak_rss_mib"]=std::stod(line.substr(6))/1024;j["rss_peak_source"]="proc-status-VmHWM";}
    }
    std::ifstream rollup("/proc/self/smaps_rollup");
    while(std::getline(rollup,line)) if(line.rfind("Pss:",0)==0) j["pss_mib"]=std::stod(line.substr(4))/1024;
    return j;
}
void write_csv(const std::string& path,const Json& row) {
    if(path.empty())return;
    if(fs::path(path).has_parent_path())fs::create_directories(fs::path(path).parent_path());
    bool exists=fs::exists(path)&&fs::file_size(path);
    std::ofstream out(path,std::ios::app);
    if(!out)throw std::runtime_error("Cannot write CSV");
    auto escaped=[](std::string s){std::string r="\"";for(char ch:s){if(ch=='\"')r+='\"';r+=ch;}return r+'\"';};
    if(!exists){bool first=true;for(auto it=row.begin();it!=row.end();++it){if(!first)out<<',';first=false;out<<escaped(it.key());}out<<'\n';}
    bool first=true;for(auto it=row.begin();it!=row.end();++it){if(!first)out<<',';first=false;out<<escaped(it.value().is_string()?it.value().get<std::string>():it.value().dump());}out<<'\n';
}
void emit(const Config& cfg,const Json& j) {
    if(cfg.json.empty())std::cout<<j.dump()<<std::endl;
    else {
        if(fs::path(cfg.json).has_parent_path())fs::create_directories(fs::path(cfg.json).parent_path());
        std::ofstream stream(cfg.json,std::ios::app);if(!stream)throw std::runtime_error("Cannot write JSONL");stream<<j.dump()<<'\n';
    }
    Json row=j;row.erase("rank_stats");write_csv(cfg.csv,row);
}
#ifndef CPU_ONLY
template<class T> void broadcast_array(T* data,size_t n,MPI_Datatype type) {
    while(n){int k=int(std::min<size_t>(n,INT32_MAX));MPI_Bcast(data,k,type,0,MPI_COMM_WORLD);data+=k;n-=k;}
}
void broadcast_circuit(Circuit& c) {
    uint64_t m[6]={c.nodes,c.depth,c.max_width,c.pi.size(),c.po.size(),c.gates.size()};
    MPI_Bcast(m,6,MPI_UINT64_T,0,MPI_COMM_WORLD);
    c.nodes=m[0];c.depth=m[1];c.max_width=m[2];c.pi.resize(m[3]);c.po.resize(m[4]);c.gates.resize(m[5]);
    broadcast_array(c.pi.data(),c.pi.size(),MPI_UINT32_T);
    broadcast_array(c.po.data(),c.po.size(),MPI_UINT32_T);
    broadcast_array(reinterpret_cast<uint32_t*>(c.gates.data()),3*c.gates.size(),MPI_UINT32_T);
}
// Allocate disjoint logical CPUs on each node, respecting each task's initial
// cpuset. Smallest masks are assigned first (SLURM disjoint masks also work).
std::vector<int> rank_cpus(int threads) {
    auto allowed=allowed_cpus();
    MPI_Comm local;MPI_Comm_split_type(MPI_COMM_WORLD,MPI_COMM_TYPE_SHARED,0,MPI_INFO_NULL,&local);
    int lr,ls;MPI_Comm_rank(local,&lr);MPI_Comm_size(local,&ls);
    std::vector<int> mask(CPU_SETSIZE),all(CPU_SETSIZE*ls);
    for(int c:allowed)mask[c]=1;
    MPI_Allgather(mask.data(),CPU_SETSIZE,MPI_INT,all.data(),CPU_SETSIZE,MPI_INT,local);
    std::vector<int> order(ls);std::iota(order.begin(),order.end(),0);
    std::stable_sort(order.begin(),order.end(),[&](int a,int b){return std::accumulate(all.begin()+a*CPU_SETSIZE,all.begin()+(a+1)*CPU_SETSIZE,0)<std::accumulate(all.begin()+b*CPU_SETSIZE,all.begin()+(b+1)*CPU_SETSIZE,0);});
    std::vector<int> used(CPU_SETSIZE),chosen;
    for(int r:order) {
        int assigned=0;
        for(int c=0;c<CPU_SETSIZE && assigned<threads;++c)if(all[r*CPU_SETSIZE+c]&&!used[c]){used[c]=1;++assigned;if(r==lr)chosen.push_back(c);}
        if(assigned<threads)throw std::runtime_error("Disjoint CPU allocation unavailable; reduce ranks/threads or correct binding");
    }
    MPI_Comm_free(&local);bind_cpu(chosen[0]);return chosen;
}
std::vector<Json> gather_json(const Json& local) {
    std::string text=local.dump();if(text.size()>INT32_MAX)throw std::runtime_error("Rank telemetry too large");
    int len=text.size();std::vector<int> lens(world),disp(world);
    MPI_Gather(&len,1,MPI_INT,lens.data(),1,MPI_INT,0,MPI_COMM_WORLD);
    size_t total=0;
    if(!rank_id)for(int r=0;r<world;++r){if(total+size_t(lens[r])>INT32_MAX)throw std::runtime_error("Telemetry too large");disp[r]=total;total+=lens[r];}
    std::vector<char> buffer(total);
    MPI_Gatherv(text.data(),len,MPI_CHAR,buffer.data(),lens.data(),disp.data(),MPI_CHAR,0,MPI_COMM_WORLD);
    std::vector<Json> result;
    if(!rank_id)for(int r=0;r<world;++r)result.push_back(Json::parse(std::string(buffer.data()+disp[r],lens[r])));
    return result;
}
#else
void broadcast_circuit(Circuit&) {}
std::vector<int> rank_cpus(int threads) {auto ids=allowed_cpus();if(int(ids.size())<threads)throw std::runtime_error("Oversubscription");ids.resize(threads);bind_cpu(ids[0]);return ids;}
std::vector<Json> gather_json(const Json& local) {return {local};}
#endif
uint64_t check_node_memory(uint64_t rank_estimate) {
    uint64_t total=rank_estimate,available=0;
    std::ifstream meminfo("/proc/meminfo");std::string line;
    while(std::getline(meminfo,line))if(line.rfind("MemAvailable:",0)==0)available=std::stoull(line.substr(13))*1024;
    // Account conservatively for MPI/runtime and telemetry on every rank.
    total+=UINT64_C(64)*1024*1024;
#ifndef CPU_ONLY
    MPI_Comm local;MPI_Comm_split_type(MPI_COMM_WORLD,MPI_COMM_TYPE_SHARED,0,MPI_INFO_NULL,&local);
    uint64_t sum=0,minimum=0;
    MPI_Allreduce(&total,&sum,1,MPI_UINT64_T,MPI_SUM,local);
    MPI_Allreduce(&available,&minimum,1,MPI_UINT64_T,MPI_MIN,local);
    total=sum;available=minimum;MPI_Comm_free(&local);
#endif
    if(!available || total>available/100*65)throw std::runtime_error("Estimated aggregate node buffers exceed 65% of current MemAvailable; reduce patterns/tile/threads/ranks");
    return total;
}
struct Phase {
    double input=0,packing=0,scatter=0,compute=0,gather=0,reorder=0,scheduling=0,wait=0,broadcast=0;
    size_t words=0,tiles=0,tasks=0,logical_bytes=0,messages=0,tail_padding=0;
};
// All per-PI windows have <= INT_MAX elements, so counts/displacements cannot
// overflow even when the full node-major allocation is larger than INT_MAX.
#ifndef CPU_ONLY
void per_pi_transfer(bool scatter,size_t rows,size_t words,const std::vector<size_t>& edges,
                     std::vector<uint64_t>& global,std::vector<uint64_t>& local,bool nonblocking) {
    size_t local_words=edges[rank_id+1]-edges[rank_id];
    std::vector<int> counts(world),disp(world);
    for(size_t p=0;p<rows;++p) for(size_t base=0;base<words;) {
        size_t end=base+std::min<size_t>(words-base,INT32_MAX),mine=0,offset=0;
        for(int r=0;r<world;++r){size_t a=std::max(base,edges[r]),b=std::min(end,edges[r+1]);counts[r]=b>a?b-a:0;disp[r]=counts[r]?a-base:0;}
        mine=counts[rank_id];if(mine)offset=std::max(base,edges[rank_id])-edges[rank_id];
        uint64_t* lp=mine?local.data()+p*local_words+offset:nullptr;
        uint64_t* gp=rank_id?nullptr:global.data()+p*words+base;
        MPI_Request req;
        if(scatter) {
            if(nonblocking)MPI_Iscatterv(gp,counts.data(),disp.data(),MPI_UINT64_T,lp,mine,MPI_UINT64_T,0,MPI_COMM_WORLD,&req);
            else MPI_Scatterv(gp,counts.data(),disp.data(),MPI_UINT64_T,lp,mine,MPI_UINT64_T,0,MPI_COMM_WORLD);
        }else {
            if(nonblocking)MPI_Igatherv(lp,mine,MPI_UINT64_T,gp,counts.data(),disp.data(),MPI_UINT64_T,0,MPI_COMM_WORLD,&req);
            else MPI_Gatherv(lp,mine,MPI_UINT64_T,gp,counts.data(),disp.data(),MPI_UINT64_T,0,MPI_COMM_WORLD);
        }
        if(nonblocking)MPI_Wait(&req,MPI_STATUS_IGNORE);
        base=end;
    }
}
void send_words(uint64_t* p,size_t n,int peer,int tag,bool send) {
    while(n){int k=std::min<size_t>(n,INT32_MAX);if(send)MPI_Send(p,k,MPI_UINT64_T,peer,tag,MPI_COMM_WORLD);else MPI_Recv(p,k,MPI_UINT64_T,peer,tag,MPI_COMM_WORLD,MPI_STATUS_IGNORE);p+=k;n-=k;}
}
#endif
struct Buffers {std::vector<uint64_t> input,output,send,receive;size_t bytes()const{return 8*(input.capacity()+output.capacity()+send.capacity()+receive.capacity());}};
void static_round(const Circuit& c,const Config& cfg,Pool& pool,const std::vector<size_t>& edges,
                  const std::vector<uint64_t>& global_input,std::vector<uint64_t>& output,Buffers& buf,Phase& t) {
    size_t words=edges.back(),n=edges[rank_id+1]-edges[rank_id];
    t.words=n;t.tiles=(n+cfg.tile-1)/cfg.tile;t.tasks=t.tiles;
    double tick=wall();buf.input.resize(c.pi.size()*n);buf.output.resize(c.po.size()*n);
    if(cfg.input_distribution=="distributed")generate(buf.input,c.pi.size(),n,edges[rank_id],cfg.seed);
    t.input+=wall()-tick;
#ifndef CPU_ONLY
    bool packed_layout=cfg.layout=="rank-major" && words*std::max(c.pi.size(),c.po.size())<=INT32_MAX;
    std::vector<int> counts(world),disp(world);
    auto prepare=[&](size_t rows){size_t off=0;for(int r=0;r<world;++r){counts[r]=(edges[r+1]-edges[r])*rows;disp[r]=off;off+=counts[r];}};
    if(cfg.input_distribution=="centralized") {
        if(packed_layout) {
            tick=wall();prepare(c.pi.size());
            if(!rank_id){buf.send.resize(global_input.size());for(int r=0;r<world;++r){size_t nw=edges[r+1]-edges[r];for(size_t p=0;p<c.pi.size();++p)std::copy_n(global_input.data()+p*words+edges[r],nw,buf.send.data()+disp[r]+p*nw);}}
            t.packing+=wall()-tick;tick=wall();
            if(cfg.communication=="nonblocking"){MPI_Request req;MPI_Iscatterv(buf.send.data(),counts.data(),disp.data(),MPI_UINT64_T,buf.input.data(),buf.input.size(),MPI_UINT64_T,0,MPI_COMM_WORLD,&req);MPI_Wait(&req,MPI_STATUS_IGNORE);}
            else MPI_Scatterv(buf.send.data(),counts.data(),disp.data(),MPI_UINT64_T,buf.input.data(),buf.input.size(),MPI_UINT64_T,0,MPI_COMM_WORLD);
        } else {tick=wall();per_pi_transfer(true,c.pi.size(),words,edges,const_cast<std::vector<uint64_t>&>(global_input),buf.input,cfg.communication=="nonblocking");}
        t.scatter+=wall()-tick;
    }
#else
    if(cfg.input_distribution=="centralized")buf.input=global_input;
#endif
    tick=wall();pool.run(buf.input,buf.output,n);t.compute+=wall()-tick;
#ifndef CPU_ONLY
    tick=wall();
    if(packed_layout) {
        prepare(c.po.size());if(!rank_id)buf.receive.resize(c.po.size()*words);
        if(cfg.communication=="nonblocking"){MPI_Request req;MPI_Igatherv(buf.output.data(),buf.output.size(),MPI_UINT64_T,buf.receive.data(),counts.data(),disp.data(),MPI_UINT64_T,0,MPI_COMM_WORLD,&req);MPI_Wait(&req,MPI_STATUS_IGNORE);}
        else MPI_Gatherv(buf.output.data(),buf.output.size(),MPI_UINT64_T,buf.receive.data(),counts.data(),disp.data(),MPI_UINT64_T,0,MPI_COMM_WORLD);
        t.gather+=wall()-tick;tick=wall();
        if(!rank_id){output.resize(c.po.size()*words);for(int r=0;r<world;++r){size_t nw=edges[r+1]-edges[r];for(size_t p=0;p<c.po.size();++p)std::copy_n(buf.receive.data()+disp[r]+p*nw,nw,output.data()+p*words+edges[r]);}}
        t.reorder+=wall()-tick;
    } else {if(!rank_id)output.resize(c.po.size()*words);per_pi_transfer(false,c.po.size(),words,edges,output,buf.output,cfg.communication=="nonblocking");t.gather+=wall()-tick;}
    if(!rank_id)t.logical_bytes=(words-n)*(c.po.size()+(cfg.input_distribution=="centralized"?c.pi.size():0))*8;
#else
    output=buf.output;
#endif
}
void dynamic_round(const Circuit& c,const Config& cfg,Pool& pool,size_t words,const std::vector<uint64_t>& global_input,
                   std::vector<uint64_t>& output,Buffers& buf,Phase& t) {
#ifdef CPU_ONLY
    (void)c;(void)cfg;(void)pool;(void)words;(void)global_input;(void)output;(void)buf;(void)t;
    throw std::runtime_error("Dynamic MPI requires MPI binary and >=2 ranks");
#else
    if(world<2)throw std::runtime_error("Dedicated master requires at least 2 ranks");
    // Four explicit tags. REQUEST is the worker's work request; RESULT carries
    // [task_id,start_word,word_count,tile_count], then packed output payload.
    constexpr int REQUEST=10,ASSIGN=11,RESULT=12,TERMINATE=13;
    const size_t total_tiles=(words+cfg.tile-1)/cfg.tile;
    if(!rank_id) {
        output.assign(c.po.size()*words,0);size_t next=0,finished_workers=0,completed=0;
        std::vector<std::vector<uint64_t>> inflight(world);
        std::vector<uint8_t> seen(total_tiles);
        while(finished_workers<size_t(world-1)) {
            double tick=wall();MPI_Status status;uint64_t meta[4]={};
            MPI_Recv(meta,4,MPI_UINT64_T,MPI_ANY_SOURCE,MPI_ANY_TAG,MPI_COMM_WORLD,&status);
            t.wait+=wall()-tick;++t.messages;int source=status.MPI_SOURCE;
            tick=wall();
            if(status.MPI_TAG==RESULT) {
                if(inflight[source].size()!=4 || !std::equal(meta,meta+4,inflight[source].begin()))throw std::runtime_error("Unexpected/duplicate task result");
                size_t start=meta[1],n=meta[2];buf.receive.resize(c.po.size()*n);
                double receive=wall();send_words(buf.receive.data(),buf.receive.size(),source,RESULT,false);t.gather+=wall()-receive;
                for(size_t p=0;p<c.po.size();++p)std::copy_n(buf.receive.data()+p*n,n,output.data()+p*words+start);
                for(size_t tile=start/cfg.tile;tile<start/cfg.tile+meta[3];++tile){if(tile>=seen.size() || seen[tile])throw std::runtime_error("Duplicate tile");seen[tile]=1;++completed;}
                inflight[source].clear();t.logical_bytes+=buf.receive.size()*8;t.messages+=(buf.receive.size()+INT32_MAX-1)/INT32_MAX;
            } else if(status.MPI_TAG!=REQUEST)throw std::runtime_error("Unexpected scheduling tag");
            // RESULT is followed by a new REQUEST, so task assignment only
            // occurs after REQUEST; no blocking wait for a specific worker.
            if(status.MPI_TAG==REQUEST) {
                if(next==total_tiles){MPI_Send(meta,4,MPI_UINT64_T,source,TERMINATE,MPI_COMM_WORLD);++finished_workers;++t.messages;}
                else {
                    size_t chunk=cfg.mpi_chunk;
                    if(cfg.mpi_schedule=="guided")chunk=std::max<size_t>(1,std::min(cfg.mpi_chunk,(total_tiles-next+2*(world-1)-1)/(2*(world-1))));
                    size_t tiles=std::min(chunk,total_tiles-next),start=next*cfg.tile,n=std::min(words-start,tiles*cfg.tile);
                    meta[0]=next;meta[1]=start;meta[2]=n;meta[3]=tiles;inflight[source].assign(meta,meta+4);next+=tiles;++t.tasks;
                    MPI_Send(meta,4,MPI_UINT64_T,source,ASSIGN,MPI_COMM_WORLD);++t.messages;
                    if(cfg.input_distribution=="centralized") {
                        buf.send.resize(c.pi.size()*n);
                        for(size_t p=0;p<c.pi.size();++p)std::copy_n(global_input.data()+p*words+start,n,buf.send.data()+p*n);
                        double transfer=wall();send_words(buf.send.data(),buf.send.size(),source,ASSIGN,true);t.scatter+=wall()-transfer;
                        t.logical_bytes+=buf.send.size()*8;t.messages+=(buf.send.size()+INT32_MAX-1)/INT32_MAX;
                    }
                }
            }
            t.scheduling+=wall()-tick;
        }
        if(completed!=total_tiles)throw std::runtime_error("Missing task results");
        t.logical_bytes+=(t.tasks*3+2*(world-1))*32;
    } else {
        for(;;) {
            uint64_t meta[4]={};double tick=wall();MPI_Send(meta,4,MPI_UINT64_T,0,REQUEST,MPI_COMM_WORLD);
            MPI_Status status;MPI_Recv(meta,4,MPI_UINT64_T,0,MPI_ANY_TAG,MPI_COMM_WORLD,&status);t.wait+=wall()-tick;
            if(status.MPI_TAG==TERMINATE)break;
            if(status.MPI_TAG!=ASSIGN)throw std::runtime_error("Expected assignment");
            size_t start=meta[1],n=meta[2];buf.input.resize(c.pi.size()*n);
            tick=wall();
            if(cfg.input_distribution=="distributed"){generate(buf.input,c.pi.size(),n,start,cfg.seed);t.input+=wall()-tick;}
            else {send_words(buf.input.data(),buf.input.size(),0,ASSIGN,false);t.scatter+=wall()-tick;}
            tick=wall();pool.run(buf.input,buf.output,n);t.compute+=wall()-tick;t.words+=n;t.tiles+=meta[3];++t.tasks;
            if(start+n==words && cfg.patterns%64)t.tail_padding=64-cfg.patterns%64;
            tick=wall();MPI_Send(meta,4,MPI_UINT64_T,0,RESULT,MPI_COMM_WORLD);send_words(buf.output.data(),buf.output.size(),0,RESULT,true);t.gather+=wall()-tick;
        }
    }
#endif
}
int main(int argc,char** argv) {
    try {
        Config cfg=options(argc,argv);double init_start=now();int provided=0;
#ifndef CPU_ONLY
        MPI_Init_thread(&argc,&argv,MPI_THREAD_FUNNELED,&provided);
        MPI_Comm_rank(MPI_COMM_WORLD,&rank_id);MPI_Comm_size(MPI_COMM_WORLD,&world);
        if(provided<MPI_THREAD_FUNNELED)throw std::runtime_error("MPI_THREAD_FUNNELED unavailable");
#else
        if(cfg.mpi_schedule!="static")throw std::runtime_error("CPU baseline uses static outer partition");
#endif
        double init_ms=(now()-init_start)*1000;
        auto cpus=rank_cpus(cfg.threads);
        double parse_start=wall();Circuit circuit;
        if(!rank_id)circuit=read_circuit(cfg.circuit);
        if(!rank_id)write_graph_metadata(cfg.metadata_file,circuit.nodes,circuit.pi,circuit.po,circuit.gates);
        double parse_ms=(wall()-parse_start)*1000;
        double bt=wall();broadcast_circuit(circuit);double initial_broadcast=max_time(wall()-bt)*1000;
        size_t words=cfg.patterns/64+(cfg.patterns%64!=0);
        const bool dynamic=cfg.mpi_schedule=="dynamic"||cfg.mpi_schedule=="guided";
        // Conservative per-rank safety cap. Root's full input/output/reference
        // allocations are included; non-root intermediates remain tiled.
        uint64_t estimate=uint64_t(circuit.nodes)*std::min(cfg.tile,words)*8*cfg.threads;
        estimate+=uint64_t(circuit.pi.size()+circuit.po.size())*words*16;
        if(!rank_id)estimate+=uint64_t(circuit.pi.size()+circuit.po.size()*3)*words*16;
        if(estimate>UINT64_C(1200)*1024*1024)throw std::runtime_error("Estimated rank buffers exceed conservative 1200 MiB cap; reduce tile/patterns/threads");
        uint64_t estimated_node_bytes=check_node_memory(estimate);
        Pool pool(circuit,cfg,cpus);Buffers buf;
        std::vector<double> weights(world,1.0),rates(world,0);
        double calibration=0;
        if(cfg.mpi_schedule=="weighted") {
            barrier();double start=wall();std::vector<uint64_t> in,out;
            generate(in,circuit.pi.size(),cfg.tile*4,0,cfg.seed^UINT64_C(0xfedcba9876543210));
            for(int r=0;r<2;++r)pool.run(in,out,cfg.tile*4);
            double t=wall();for(int r=0;r<5;++r)pool.run(in,out,cfg.tile*4);
            double throughput=double(cfg.tile*4)*64*5/std::max(wall()-t,1e-9);
#ifndef CPU_ONLY
            MPI_Allgather(&throughput,1,MPI_DOUBLE,weights.data(),1,MPI_DOUBLE,MPI_COMM_WORLD);
#else
            weights[0]=throughput;
#endif
            rates=weights;calibration=max_time(wall()-start)*1000;
        } else if(cfg.mpi_schedule=="hardware") {
            if(cfg.weights.empty())throw std::runtime_error("Hardware weights must be explicit via --weights 1,2,... (record source in manifest)");
            std::stringstream ss(cfg.weights);std::string s;size_t r=0;
            while(std::getline(ss,s,',')){if(r==weights.size())throw std::runtime_error("Too many weights");weights[r++]=std::stod(s);}
            if(r!=weights.size())throw std::runtime_error("One weight per rank required");
        }
        auto edges=(cfg.mpi_schedule=="weighted"||cfg.mpi_schedule=="hardware")?weighted_partition(words,cfg.tile,weights):equal_partition(words,world);
        std::vector<uint64_t> global_input,output,reference;
        double oracle_ms=0,input_load_ms=0,reference_load_ms=0;
        if(!rank_id && !cfg.input_file.empty()){double s=wall();global_input=read_word_file(cfg.input_file,circuit.pi.size(),cfg.patterns);input_load_ms=(wall()-s)*1000;}
        // Independent scalar oracle is outside every timed application sample.
        if(!rank_id && cfg.verify){
            double s=wall();
            if(!cfg.reference_file.empty()){reference=read_word_file(cfg.reference_file,circuit.po.size(),cfg.patterns,true);reference_load_ms=(wall()-s)*1000;}
            else {if(cfg.input_file.empty())generate(global_input,circuit.pi.size(),words,0,cfg.seed);reference=scalar(circuit,global_input,words);mask_tail(reference,circuit.po.size(),words,cfg.patterns);oracle_ms=(wall()-s)*1000;}
            if(cfg.input_distribution=="distributed")std::vector<uint64_t>().swap(global_input);
        }
        barrier();
        char hostname[256]={};gethostname(hostname,sizeof(hostname)-1);
        std::string run_id=env("AIG_RUN_ID");if(run_id.empty())run_id=std::to_string(std::chrono::system_clock::now().time_since_epoch().count());
#ifndef CPU_ONLY
        int rid_size=rank_id?0:run_id.size();MPI_Bcast(&rid_size,1,MPI_INT,0,MPI_COMM_WORLD);run_id.resize(rid_size);MPI_Bcast(run_id.data(),rid_size,MPI_CHAR,0,MPI_COMM_WORLD);
#endif
        for(int repeat=-cfg.warmup;repeat<cfg.repeat;++repeat) {
            if(!cfg.recycle){buf=Buffers{};if(!rank_id){if(cfg.input_file.empty())std::vector<uint64_t>().swap(global_input);std::vector<uint64_t>().swap(output);}}
            pool.reset_stats();Phase t;barrier();double start=wall();
            if(!cfg.metadata_reuse){double s=wall();broadcast_circuit(circuit);t.broadcast=wall()-s;}
            if(!rank_id && cfg.input_distribution=="centralized" && cfg.input_file.empty()){double s=wall();generate(global_input,circuit.pi.size(),words,0,cfg.seed);t.input+=wall()-s;}
            if(dynamic)dynamic_round(circuit,cfg,pool,words,global_input,output,buf,t);
            else static_round(circuit,cfg,pool,edges,global_input,output,buf,t);
            if(!rank_id)mask_tail(output,circuit.po.size(),words,cfg.patterns);
            double elapsed=wall()-start,total=max_time(elapsed)*1000;
            if(!rank_id && cfg.verify)verify_output_words(output.data(),output.size(),reference,words);
            bool correct=!cfg.verify || rank_id || output==reference;
            int ok=correct?1:0;
#ifndef CPU_ONLY
            MPI_Bcast(&ok,1,MPI_INT,0,MPI_COMM_WORLD);
#endif
            if(!ok)throw std::runtime_error("Scalar output mismatch");
            if(!rank_id && repeat==cfg.repeat-1)write_word_file_raw(cfg.output_file,circuit.po.size(),cfg.patterns,output.data());
            if(repeat<0)continue;
            barrier();Json local=memory();
            size_t actual_patterns=t.words*64-t.tail_padding;
            if(!dynamic && words && edges[rank_id+1]==words && t.words && cfg.patterns%64)actual_patterns-=64-cfg.patterns%64;
            Json threads=Json::array();for(auto& w:pool.stats())threads.push_back({{"thread",w.id},{"cpu",w.cpu},{"tiles",w.tiles},{"elapsed_ms",w.elapsed*1000},{"buffer_bytes",w.buffer.capacity()*8}});
            local.update({{"rank",rank_id},{"hostname",hostname},{"cpu_model",cpu_model()},{"cpus",cpus},{"assigned_words",t.words},{"assigned_patterns",actual_patterns},{"assigned_tiles",t.tiles},{"completed_tasks",t.tasks},{"compute_ms",t.compute*1000},{"scatter_ms",t.scatter*1000},{"gather_ms",t.gather*1000},{"input_generation_ms",t.input*1000},{"packing_ms",t.packing*1000},{"reorder_ms",t.reorder*1000},{"broadcast_ms",t.broadcast*1000},{"wait_ms",t.wait*1000},{"scheduling_ms",t.scheduling*1000},{"elapsed_ms",elapsed*1000},{"thread_stats",threads},{"circuit_bytes",circuit.bytes()},{"local_input_bytes",buf.input.capacity()*8},{"local_output_bytes",buf.output.capacity()*8},{"thread_buffer_bytes",pool.bytes()},{"send_buffer_bytes",buf.send.capacity()*8},{"receive_buffer_bytes",buf.receive.capacity()*8},{"explicit_allocated_bytes",buf.bytes()+pool.bytes()+circuit.bytes()+(global_input.capacity()+output.capacity()+reference.capacity())*8},{"calibrated_throughput",rates[rank_id]},{"partition_weight",weights[rank_id]}});
            local["cpu_policy"]=cfg.cpu_policy;
            local["cpu_min_gate_words"]=cfg.min_gate_words;
            local["effective_tile_words"]=pool.effective_tile();
            local["effective_workers"]=pool.effective_workers();
            local["cpu_tuning_total_ms"]=pool.tuning_ms();
            local["cpu_tuning_calls"]=pool.tuning_count();
            local["cpu_tune_cache_hits"]=pool.tuning_cache_hits();
            local["assigned_words_start"]=dynamic?Json(nullptr):Json(edges[rank_id]);
            auto all=gather_json(local);
            if(!rank_id) {
                double max_compute=0,sum_compute=0,max_rss=0,sum_rss=0,sum_current=0,sum_pss=0;size_t bytes=0,active=0;
                auto maximum=[&](const char* key){double m=0;for(auto& r:all)m=std::max(m,r[key].get<double>());return m;};
                for(auto& r:all){double ct=r["compute_ms"];max_compute=std::max(max_compute,ct);if(r["assigned_words"].get<size_t>()){++active;sum_compute+=ct;}max_rss=std::max(max_rss,r["peak_rss_mib"].get<double>());sum_rss+=r["peak_rss_mib"].get<double>();sum_current+=r["current_rss_mib"].get<double>();if(!r["pss_mib"].is_null())sum_pss+=r["pss_mib"].get<double>();bytes+=r["explicit_allocated_bytes"].get<size_t>();}
                double lbe=active&&max_compute>0?sum_compute/(active*max_compute):0;
                std::string implementation;
#ifdef CPU_ONLY
                implementation=cfg.threads==1?"cpu-single":"pthread";
#else
                implementation=cfg.threads==1?"mpi":"hybrid";
#endif
                double scatter=maximum("scatter_ms"),gather=maximum("gather_ms"),bc=maximum("broadcast_ms");
                Json row={{"run_id",run_id},{"timestamp",std::chrono::system_clock::to_time_t(std::chrono::system_clock::now())},{"git_commit",env("AIG_GIT_COMMIT")},{"job_id",env("SLURM_JOB_ID")},{"partition",env("SLURM_JOB_PARTITION")},{"slurm_nodelist",env("SLURM_NODELIST")},{"hostname",hostname},{"cpu_model",cpu_model()},{"circuit",cfg.circuit},{"implementation",implementation},{"node_count",circuit.nodes},{"gate_count",circuit.gates.size()},{"pi_count",circuit.pi.size()},{"po_count",circuit.po.size()},{"depth",circuit.depth},{"max_level_width",circuit.max_width},{"pattern_count",cfg.patterns},{"mpi_ranks",world},{"threads_per_rank",cfg.threads},{"total_workers",world*cfg.threads},{"active_compute_workers",(dynamic?world-1:world)*cfg.threads},{"master_reserved_cpus",dynamic?cfg.threads:0},{"simd",cfg.simd},{"groups",cfg.groups},{"tile_words",cfg.tile},{"mpi_schedule",cfg.mpi_schedule},{"mpi_chunk",cfg.mpi_chunk},{"thread_schedule",cfg.thread_schedule},{"thread_chunk",cfg.thread_chunk},{"communication_method",cfg.communication},{"input_distribution",cfg.input_distribution},{"layout",cfg.layout},{"buffer_recycling",cfg.recycle},{"metadata_reuse",cfg.metadata_reuse},{"warmup",cfg.warmup},{"repeats",cfg.repeat},{"repeat_id",repeat},{"seed",cfg.seed},{"mpi_initialization_ms",init_ms},{"parsing_ms",parse_ms},{"initial_broadcast_ms",initial_broadcast},{"calibration_ms",calibration},{"oracle_ms",oracle_ms},{"broadcast_ms",bc},{"input_generation_ms",maximum("input_generation_ms")},{"packing_ms",maximum("packing_ms")},{"scatter_ms",scatter},{"compute_ms",max_compute},{"gather_ms",gather},{"output_reordering_ms",maximum("reorder_ms")},{"wait_ms",maximum("wait_ms")},{"scheduling_ms",t.scheduling*1000},{"total_ms",total},{"throughput",cfg.patterns/(total/1000)},{"geps",double(circuit.gates.size())*cfg.patterns/(total/1000)},{"load_balance_efficiency",lbe},{"peak_rank_rss_mib",max_rss},{"sum_rank_peak_rss_mib",sum_rss},{"sampled_sum_current_rss_mib",sum_current},{"sampled_sum_pss_mib",sum_pss},{"explicit_allocated_bytes",bytes},{"logical_payload_bytes",t.logical_bytes},{"scheduler_payload_bytes",dynamic?(t.tasks*3+2*(world-1))*32:0},{"scheduler_send_calls",dynamic?t.messages:0},{"dispatch_count",dynamic?t.tasks:0},{"correctness",cfg.verify?"PASS":"NOT_CHECKED"},{"status","measured"},{"rank_stats",all}};
                row["communication_ratio_note"]="Critical-rank MPI API time including wait/idle, not network transfer alone. Stage maxima cannot be summed for wall time; nonblocking waits immediately, no overlap claim.";
                row["point_to_point_api_calls_rank0"]=dynamic?t.messages:0;
                row["telemetry_schema"]=3;
                row["cpu_policy"]=cfg.cpu_policy;
                row["cpu_tuning_total_ms_max_rank"]=maximum("cpu_tuning_total_ms");
                row["input_source"]=cfg.input_file.empty()?"generated":"external-file";
                row["verification_reference"]=cfg.reference_file.empty()?"custom-scalar":"ABC original packed output";
                row["input_load_ms"]=input_load_ms;
                row["reference_load_ms"]=reference_load_ms;
                row["configured_compute_workers"]=row["active_compute_workers"];
                size_t busy_threads=0;for(auto& r:all)for(auto& thread:r["thread_stats"])if(thread["tiles"].get<size_t>())++busy_threads;
                row["active_compute_workers"]=busy_threads;
                row["active_compute_ranks"]=active;
                row["estimated_node_bytes_rank0_host"]=estimated_node_bytes;
                row.erase("scheduler_send_calls");
                // Critical path communication API time of the slowest elapsed
                // rank, rather than summing maxima from different ranks.
                auto critical=std::max_element(all.begin(),all.end(),[](const Json& a,const Json& b){return a["elapsed_ms"].get<double>()<b["elapsed_ms"].get<double>();});
                row["communication_ratio"]=(critical->at("scatter_ms").get<double>()+critical->at("gather_ms").get<double>()+critical->at("broadcast_ms").get<double>()+critical->at("wait_ms").get<double>())/total;
                row["load_imbalance"]=sum_compute>0?max_compute/(sum_compute/std::max<size_t>(1,active)):0;
                std::vector<std::string> hosts;for(auto& r:all)hosts.push_back(r["hostname"]);std::sort(hosts.begin(),hosts.end());hosts.erase(std::unique(hosts.begin(),hosts.end()),hosts.end());row["node_count_allocated"]=hosts.size();
                uint64_t hash=0;for(size_t k=0;k<output.size();++k)hash^=mix(output[k]^mix(k));row["output_hash"]=hash;
                emit(cfg,row);
            }
        }
#ifndef CPU_ONLY
        MPI_Finalize();
#endif
        return 0;
    } catch(const std::exception& e) {
        std::cerr<<"rank "<<rank_id<<": "<<e.what()<<std::endl;
#ifndef CPU_ONLY
        int initialized=0,finalized=0;MPI_Initialized(&initialized);if(initialized)MPI_Finalized(&finalized);if(initialized&&!finalized)MPI_Abort(MPI_COMM_WORLD,1);
#endif
        return 1;
    }
}
