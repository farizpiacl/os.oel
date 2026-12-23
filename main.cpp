
#include <iostream>
#include <fstream>
#include <sstream>
#include <vector>
#include <string>
#include <algorithm>
#include <iomanip>
#include <queue>
#include <map>
#include <memory>
#include <set>
#include <numeric>
#include <pthread.h>
#include <semaphore.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/types.h>
#include <signal.h>
#include <ctime>
#include <cstdlib>
using namespace std;

struct Job {
    string pid; int arrival=0, burst=0, priority=0, memory=0, track=0;
    int remaining=0, ct=0, tat=0, wt=0;
};
vector<Job> loadJobs(const string& file) {
    ifstream in(file); if(!in) throw runtime_error("Cannot open "+file);
    vector<Job> v; string line;
    while(getline(in,line)) {
        if(line.empty() || line[0]=='#') continue;
        replace(line.begin(),line.end(),',',' ');
        stringstream ss(line); Job j;
        if(ss>>j.pid>>j.arrival>>j.burst>>j.priority>>j.memory>>j.track) {
            if(j.arrival<0||j.burst<=0||j.priority<0||j.memory<=0||j.track<0||j.track>199)
                throw runtime_error("Invalid job row: "+line);
            j.remaining=j.burst; v.push_back(j);
        }
    }
    if(v.empty()) throw runtime_error("No jobs found in "+file);
    return v;
}
void childProcesses(const vector<Job>& jobs) {
    cout<<"\n--- fork()/waitpid() child-process demonstration ---\n";
    vector<pair<pid_t,string>> children;
    for(const auto& j:jobs) {
        pid_t p=fork();
        if(p<0) { perror("fork"); continue; }
        if(p==0) _exit(stoi(j.pid.substr(1)) & 255);
        children.push_back({p,j.pid});
    }
    for(auto [p,id]:children) {
        int status=0; pid_t r=waitpid(p,&status,0);
        if(r>0) cout<<left<<setw(8)<<id<<" OS-PID="<<setw(8)<<p
            <<" exit="<<(WIFEXITED(status)?WEXITSTATUS(status):-1)
            <<" reaped-at="<<time(nullptr)<<"\n";
    }
    cout<<"All created children have been reaped.\n";
}
struct Result { string name; vector<Job> jobs; int switches=0; double avgWT=0; vector<string> gantt; };
class Scheduler {
public: virtual ~Scheduler()=default; virtual Result run(const vector<Job>&,int)=0;
};
void finish(Result& r) {
    long long sum=0; for(auto& j:r.jobs) { j.tat=j.ct-j.arrival; j.wt=j.tat-j.burst; sum+=j.wt; }
    r.avgWT=(double)sum/r.jobs.size();
}
void printResult(Result r) {
    cout<<"\n"<<r.name<<"\nGantt: ";
    for(auto& s:r.gantt) cout<<"| "<<s<<" ";
    cout<<"|\n"<<left<<setw(8)<<"PID"<<setw(8)<<"CT"<<setw(8)<<"TAT"<<setw(8)<<"WT"<<"\n";
    for(auto j:r.jobs) cout<<setw(8)<<j.pid<<setw(8)<<j.ct<<setw(8)<<j.tat<<setw(8)<<j.wt<<"\n";
    cout<<"Average Waiting Time: "<<fixed<<setprecision(2)<<r.avgWT
        <<" | Context switches: "<<r.switches<<"\n";
}
class FCFS:public Scheduler { public: Result run(const vector<Job>& in,int) override {
    Result r{"FCFS",in}; auto& v=r.jobs;
    stable_sort(v.begin(),v.end(),[](auto&a,auto&b){return a.arrival<b.arrival||(a.arrival==b.arrival&&a.pid<b.pid);});
    int t=0; string last="";
    for(auto& j:v){t=max(t,j.arrival); if(last!=""&&last!=j.pid)r.switches++; r.gantt.push_back(j.pid+"("+to_string(t)+"-"+to_string(t+j.burst)+")"); t+=j.burst;j.ct=t;last=j.pid;}
    finish(r);return r;
}};
class NonPreempt:public Scheduler {
    string mode; public: explicit NonPreempt(string m):mode(m){}
    Result run(const vector<Job>& in,int) override {
        Result r{mode,in}; vector<bool> done(in.size(),false); int t=0,completed=0; string last="";
        while(completed<(int)in.size()){
            int k=-1;
            for(int i=0;i<(int)in.size();i++) if(!done[i]&&in[i].arrival<=t){
                if(k<0)k=i;
                else {
                    auto key=[&](const Job&j){return mode=="SJF"?j.burst:-j.burst;};
                    if(key(in[i])<key(in[k])||(key(in[i])==key(in[k])&&in[i].pid<in[k].pid))k=i;
                }
            }
            if(k<0){t++;continue;}
            Job j=in[k]; if(last!=""&&last!=j.pid)r.switches++;
            int start=t;t+=j.burst;r.gantt.push_back(j.pid+"("+to_string(start)+"-"+to_string(t)+")");
            r.jobs[k].ct=t;done[k]=true;completed++;last=j.pid;
        }
        finish(r);return r;
    }
};
class PriorityPre:public Scheduler { public: Result run(const vector<Job>& in,int) override {
    Result r{"Priority (Preemptive)",in}; vector<int> rem; for(auto j:in)rem.push_back(j.burst);
    int t=0,done=0,last=-1,segStart=0; vector<string> seg;
    while(done<(int)in.size()){
        int k=-1; for(int i=0;i<(int)in.size();i++) if(rem[i]>0&&in[i].arrival<=t)
            if(k<0||in[i].priority<in[k].priority||(in[i].priority==in[k].priority&&in[i].pid<in[k].pid))k=i;
        if(k!=last){if(last!=-1)seg.push_back(in[last].pid+"("+to_string(segStart)+"-"+to_string(t)+")");
            if(last!=-1&&k!=-1)r.switches++; last=k;segStart=t;}
        if(k<0){t++;continue;} rem[k]--;t++;
        if(rem[k]==0){r.jobs[k].ct=t;done++;}
    }
    if(last!=-1)seg.push_back(in[last].pid+"("+to_string(segStart)+"-"+to_string(t)+")");
    r.gantt=seg;finish(r);return r;
}};
class RoundRobin:public Scheduler { public: Result run(const vector<Job>& in,int q) override {
    Result r{"Round Robin q="+to_string(q),in}; vector<int> rem;for(auto j:in)rem.push_back(j.burst);
    vector<int> order(in.size());iota(order.begin(),order.end(),0);
    stable_sort(order.begin(),order.end(),[&](int a,int b){return in[a].arrival<in[b].arrival;});
    queue<int> ready;int t=0,ix=0,done=0,last=-1;
    while(done<(int)in.size()){
        while(ix<(int)order.size()&&in[order[ix]].arrival<=t)ready.push(order[ix++]);
        if(ready.empty()){t++;continue;}
        int k=ready.front();ready.pop();if(last!=-1&&last!=k)r.switches++;last=k;
        int start=t,run=min(q,rem[k]);rem[k]-=run;t+=run;
        r.gantt.push_back(in[k].pid+"("+to_string(start)+"-"+to_string(t)+")");
        while(ix<(int)order.size()&&in[order[ix]].arrival<=t)ready.push(order[ix++]);
        if(rem[k]>0)ready.push(k);else{r.jobs[k].ct=t;done++;}
    }
    finish(r);return r;
}};
class LRTF:public Scheduler { public: Result run(const vector<Job>& in,int) override {
    Result r{"LRTF",in};vector<int> rem;for(auto j:in)rem.push_back(j.burst);
    int t=0,done=0,last=-1,st=0;
    while(done<(int)in.size()){
        int k=-1;for(int i=0;i<(int)in.size();i++)if(rem[i]>0&&in[i].arrival<=t)
            if(k<0||rem[i]>rem[k]||(rem[i]==rem[k]&&in[i].pid<in[k].pid))k=i;
        if(k!=last){if(last!=-1)r.gantt.push_back(in[last].pid+"("+to_string(st)+"-"+to_string(t)+")");
            if(last!=-1&&k!=-1)r.switches++;last=k;st=t;}
        if(k<0){t++;continue;}rem[k]--;t++;if(rem[k]==0){r.jobs[k].ct=t;done++;}
    }
    if(last!=-1)r.gantt.push_back(in[last].pid+"("+to_string(st)+"-"+to_string(t)+")");
    finish(r);return r;
}};
void scheduling(const vector<Job>& jobs) {
    childProcesses(jobs);
    vector<unique_ptr<Scheduler>> alg;
    alg.push_back(make_unique<FCFS>());alg.push_back(make_unique<NonPreempt>("SJF"));
    alg.push_back(make_unique<PriorityPre>());alg.push_back(make_unique<RoundRobin>());
    alg.push_back(make_unique<NonPreempt>("LJF"));alg.push_back(make_unique<LRTF>());
    vector<Result> results;
    for(auto& a:alg){int q=3;auto r=a->run(jobs,q);printResult(r);results.push_back(r);}
    cout<<"\n--- Scheduler comparison ---\n";
    for(auto&r:results)cout<<left<<setw(24)<<r.name<<" Avg WT="<<r.avgWT<<" switches="<<r.switches<<"\n";
    auto best=min_element(results.begin(),results.end(),[](auto&a,auto&b){return a.avgWT<b.avgWT;});
    cout<<"Recommended: "<<best->name<<" (lowest average waiting time).\n";
    cout<<"Starvation risk: SJF, Priority and LRTF may starve long/lower-priority jobs; FCFS and RR are generally fairer.\n";
}

struct Buffer { vector<Job> data; size_t cap=3; sem_t empty,full; pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER; };
struct ProducerArg{Buffer*b;vector<Job>*jobs;int begin,end;};
void* producer(void* p){auto*a=(ProducerArg*)p;for(int i=a->begin;i<a->end;i++){sem_wait(&a->b->empty);pthread_mutex_lock(&a->b->mutex);a->b->data.push_back((*a->jobs)[i]);cout<<"Producer submitted "<<(*a->jobs)[i].pid<<"\n";pthread_mutex_unlock(&a->b->mutex);sem_post(&a->b->full);}return nullptr;}
void* consumer(void*p){auto*b=(Buffer*)p;while(true){sem_wait(&b->full);pthread_mutex_lock(&b->mutex);if(b->data.empty()){pthread_mutex_unlock(&b->mutex);sem_post(&b->empty);break;}Job j=b->data.front();b->data.erase(b->data.begin());pthread_mutex_unlock(&b->mutex);sem_post(&b->empty);if(j.pid.empty())break;cout<<"Dispatcher processed "<<j.pid<<"\n";}return nullptr;}
pthread_mutex_t rwLock=PTHREAD_MUTEX_INITIALIZER; pthread_cond_t rwCond=PTHREAD_COND_INITIALIZER;
int readers=0, waitingWriters=0;bool writing=false;int tableVersion=0;
void* reader(void*p){long id=(long)p;for(int i=0;i<3;i++){pthread_mutex_lock(&rwLock);while(writing||waitingWriters>0)pthread_cond_wait(&rwCond,&rwLock);readers++;int val=tableVersion;pthread_mutex_unlock(&rwLock);cout<<("["+to_string(time(nullptr))+"] Monitor "+to_string(id)+" reads table version "+to_string(val)+"\n");pthread_mutex_lock(&rwLock);readers--;if(readers==0)pthread_cond_broadcast(&rwCond);pthread_mutex_unlock(&rwLock);usleep(20000);}return nullptr;}
void* writer(void*){for(int i=0;i<3;i++){pthread_mutex_lock(&rwLock);waitingWriters++;while(writing||readers>0)pthread_cond_wait(&rwCond,&rwLock);waitingWriters--;writing=true;tableVersion++;cout<<"["<<time(nullptr)<<"] Kernel updates table to version "<<tableVersion<<"\n";writing=false;pthread_cond_broadcast(&rwCond);pthread_mutex_unlock(&rwLock);usleep(25000);}return nullptr;}
volatile long long counter=0; // volatile: stops -O2 collapsing the loop, so the race is visible
pthread_mutex_t counterMutex=PTHREAD_MUTEX_INITIALIZER;
void* unsafeCount(void*){for(int i=0;i<100000;i++)counter++;return nullptr;}
void* safeCount(void*){for(int i=0;i<100000;i++){pthread_mutex_lock(&counterMutex);counter++;pthread_mutex_unlock(&counterMutex);}return nullptr;}
void threading(const vector<Job>& jobs){
    cout<<"\n--- Producer Consumer ---\n";Buffer b;sem_init(&b.empty,0,3);sem_init(&b.full,0,0);
    pthread_t prod[3],cons[2];ProducerArg args[3];int n=jobs.size();
    // Start consumers first so they drain the bounded buffer while producers fill it.
    for(auto&t:cons)pthread_create(&t,nullptr,consumer,&b);
    for(int i=0;i<3;i++){args[i]={&b,(vector<Job>*)&jobs,i*n/3,(i+1)*n/3};pthread_create(&prod[i],nullptr,producer,&args[i]);}
    for(auto&t:prod)pthread_join(t,nullptr);
    // One empty job per consumer tells it to shut down.
    for(int i=0;i<2;i++){sem_wait(&b.empty);pthread_mutex_lock(&b.mutex);b.data.push_back(Job{});pthread_mutex_unlock(&b.mutex);sem_post(&b.full);}
    for(auto&t:cons)pthread_join(t,nullptr);
    sem_destroy(&b.empty);sem_destroy(&b.full);pthread_mutex_destroy(&b.mutex);
    cout<<"\n--- Writer-preference Reader Writer ---\n";pthread_t rs[3],w;
    for(long i=0;i<3;i++)pthread_create(&rs[i],nullptr,reader,(void*)i);
    pthread_create(&w,nullptr,writer,nullptr);for(auto&t:rs)pthread_join(t,nullptr);pthread_join(w,nullptr);
    cout<<"\n--- Race condition ---\n";pthread_t ts[4];counter=0;for(auto&t:ts)pthread_create(&t,nullptr,unsafeCount,nullptr);for(auto&t:ts)pthread_join(t,nullptr);
    cout<<"Without mutex: expected 400000, actual "<<counter<<"\n";
    counter=0;for(auto&t:ts)pthread_create(&t,nullptr,safeCount,nullptr);for(auto&t:ts)pthread_join(t,nullptr);
    cout<<"With mutex: expected 400000, actual "<<counter<<"\n";
}

using Vec=vector<int>;using Matrix=vector<Vec>;
bool safeState(const Matrix&alloc,const Matrix&need,Vec avail,vector<int>&seq){
    int n=alloc.size();vector<bool>done(n,false);seq.clear();bool progress=true;
    while(progress){progress=false;for(int i=0;i<n;i++)if(!done[i]){
        bool ok=true;for(int r=0;r<3;r++)if(need[i][r]>avail[r])ok=false;
        if(ok){for(int r=0;r<3;r++)avail[r]+=alloc[i][r];done[i]=true;seq.push_back(i);progress=true;}
    }}
    return seq.size()==(size_t)n;
}
void dump(const char*name,const vector<vector<int>>&m){cout<<"Matrix "<<name<<": ";for(auto&row:m){for(int x:row)cout<<x<<" ";cout<<";";}cout<<"\n";}
void deadlock(){
    cout<<"\n--- Banker safety and requests ---\n";
    Matrix a={{0,1,0},{2,0,0},{3,0,2},{2,1,1},{0,0,2}};
    Matrix mx={{7,5,3},{3,2,2},{9,0,2},{2,2,2},{4,3,3}};
    Vec avail={3,3,2};Matrix need(5,Vec(3));
    for(int i=0;i<5;i++)for(int r=0;r<3;r++)need[i][r]=mx[i][r]-a[i][r];
    dump("Allocation",a);dump("Max",mx);dump("Need",need);dump("Available",{avail});
    vector<int>seq;if(safeState(a,need,avail,seq)){cout<<"Safe sequence: ";for(int x:seq)cout<<"P"<<x<<" ";cout<<"\n";}else cout<<"Unsafe initial state\n";
    vector<pair<int,Vec>> req={{1,{1,0,2}},{4,{3,3,0}},{0,{0,2,0}}};
    for(auto [p,q]:req){bool ok=true;for(int r=0;r<3;r++)if(q[r]>need[p][r])ok=false;
        if(!ok){cout<<"P"<<p<<" DENIED: exceeds need\n";continue;}
        for(int r=0;r<3;r++)if(q[r]>avail[r])ok=false;
        if(!ok){cout<<"P"<<p<<" DENIED: resources not available\n";continue;}
        for(int r=0;r<3;r++){avail[r]-=q[r];a[p][r]+=q[r];need[p][r]-=q[r];}
        if(safeState(a,need,avail,seq))cout<<"P"<<p<<" GRANTED: state remains safe\n";
        else{for(int r=0;r<3;r++){avail[r]+=q[r];a[p][r]-=q[r];need[p][r]+=q[r];}cout<<"P"<<p<<" DENIED: leaves system unsafe\n";}
    }
    cout<<"\n--- Detection and recovery ---\n";
    a={{0,1,0},{2,0,0},{3,0,3},{2,1,1},{0,0,2}};
    Matrix request={{0,0,0},{2,0,2},{0,0,1},{1,0,0},{0,0,2}};
    avail={0,0,0};dump("Held",a);dump("Request",request);
    vector<int> victims,completion;
    auto detect=[&](){Vec work=avail;vector<bool>finish(5,false);for(int i=0;i<5;i++)if(accumulate(a[i].begin(),a[i].end(),0)==0)finish[i]=true;
        bool change=true;while(change){change=false;for(int i=0;i<5;i++)if(!finish[i]){bool ok=true;for(int r=0;r<3;r++)if(request[i][r]>work[r])ok=false;if(ok){for(int r=0;r<3;r++)work[r]+=a[i][r];finish[i]=true;completion.push_back(i);change=true;}}}
        vector<int>d;for(int i=0;i<5;i++)if(!finish[i])d.push_back(i);return d;};
    vector<int>d=detect();cout<<"Deadlocked: ";for(int x:d)cout<<"P"<<x<<" ";cout<<"\n";
    while(!d.empty()){int v=*min_element(d.begin(),d.end(),[&](int x,int y){int cx=accumulate(a[x].begin(),a[x].end(),0),cy=accumulate(a[y].begin(),a[y].end(),0);return cx==cy?x<y:cx<cy;});
        victims.push_back(v);for(int r=0;r<3;r++)avail[r]+=a[v][r];a[v]={0,0,0};request[v]={0,0,0};
        cout<<"Terminate victim P"<<v<<"; Available = ("<<avail[0]<<","<<avail[1]<<","<<avail[2]<<")\n";completion.clear();d=detect();
        cout<<"Remaining deadlocked: ";for(int x:d)cout<<"P"<<x<<" ";cout<<"\n";
    }
    cout<<"Victim order: ";for(int x:victims)cout<<"P"<<x<<" ";cout<<"\nCompletion sequence: ";for(int x:completion)cout<<"P"<<x<<" ";cout<<"\n";
}

void memory(const vector<Job>&jobs){
    cout<<"\n--- Dynamic partition allocation ---\n";
    for(string mode:{"Best Fit","Worst Fit","Next Fit"}){
        vector<int>holes={100,500,200,300,600};int next=0;
        cout<<"\n"<<mode<<"\n";
        for(auto j:jobs){int k=-1;
            if(mode=="Best Fit"||mode=="Worst Fit")for(int i=0;i<5;i++)if(holes[i]>=j.memory){
                if(k<0||(mode=="Best Fit"?holes[i]<holes[k]:holes[i]>holes[k]))k=i;}
            if(mode=="Next Fit")for(int z=0;z<5;z++){int i=(next+z)%5;if(holes[i]>=j.memory){k=i;break;}}
            if(k>=0){int remain=holes[k]-j.memory;cout<<j.pid<<" allocated "<<j.memory<<" KB in hole "<<k+1<<"; remaining hole "<<remain<<" KB\n";holes[k]=remain;next=(k+1)%5;}
            else{int free=accumulate(holes.begin(),holes.end(),0),largest=*max_element(holes.begin(),holes.end());cout<<j.pid<<" NOT allocated; free="<<free<<" largest="<<largest<<" external fragmentation="<<(free>=j.memory&&largest<j.memory?"YES":"NO")<<"\n";}
            cout<<"Holes: ";for(int h:holes)cout<<h<<" ";cout<<"\n";
        }
        cout<<"Total free memory: "<<accumulate(holes.begin(),holes.end(),0)<<" KB; largest hole: "<<*max_element(holes.begin(),holes.end())<<" KB\n";
    }
}
void disk(const vector<Job>&jobs){
    vector<int>q;for(auto j:jobs)q.push_back(j.track);int head=53;
    auto report=[&](string name,vector<int>order,int total){cout<<name<<" order: ";for(int x:order)cout<<x<<" ";cout<<" | total movement="<<total<<"\n";};
    vector<int>fc=q;int pos=head,total=0;for(int x:fc){total+=abs(x-pos);pos=x;}report("FCFS",fc,total);
    vector<int>up,down;for(int x:q)(x>=head?up:down).push_back(x);sort(up.begin(),up.end());sort(down.begin(),down.end(),greater<int>());
    vector<int>scan=up;scan.push_back(199);scan.insert(scan.end(),down.begin(),down.end());pos=head;total=0;for(int x:scan){total+=abs(x-pos);pos=x;}report("SCAN",scan,total);
    vector<int>cs=up;cs.push_back(199);cs.push_back(0);cs.insert(cs.end(),down.rbegin(),down.rend());pos=head;total=0;for(int x:cs){total+=abs(x-pos);pos=x;}report("C-SCAN",cs,total);
    vector<int>look=up;look.insert(look.end(),down.begin(),down.end());pos=head;total=0;for(int x:look){total+=abs(x-pos);pos=x;}report("LOOK",look,total);
    cout<<"Recommendation: LOOK usually avoids unnecessary travel to disk endpoints while servicing the same requests.\n";
}
void menu(const vector<Job>&jobs){
    while(true){cout<<"\n========== NIIT-OS SIMULATOR ==========\n1. Process management & CPU scheduling\n2. Multithreading & synchronization\n3. Deadlock avoidance/detection/recovery\n4. Memory management & disk scheduling\n5. Run all modules\n0. Exit\nChoice: ";int c;if(!(cin>>c))break;
        try{if(c==1)scheduling(jobs);else if(c==2)threading(jobs);else if(c==3)deadlock();else if(c==4){memory(jobs);disk(jobs);}else if(c==5){scheduling(jobs);threading(jobs);deadlock();memory(jobs);disk(jobs);}else if(c==0)break;else cout<<"Invalid choice.\n";}catch(const exception&e){cerr<<"Error: "<<e.what()<<"\n";}
    }
}
int main(int argc,char**argv){try{string file=argc>1?argv[1]:"jobs.txt";auto jobs=loadJobs(file);menu(jobs);}catch(const exception&e){cerr<<"Fatal: "<<e.what()<<"\n";return 1;}return 0;}
