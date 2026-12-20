// Horizontal sections of configuration obstacles. Single-threaded CPU kernel.
#include <algorithm>
#include <cmath>
#include <ctime>
#include <map>
#include <numeric>
#include <vector>
#include <utility>
using namespace std;
namespace {
constexpr double W=6000,H=1500,G=1.025;
constexpr int N=600;
constexpr double dy=(H+G)/N;
double now(){ timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec+1e-9*t.tv_nsec; }
struct Pt{double x,y;};
struct Pose{double id,x,y,a;};
struct Profile{
    double ax,ay,width,theta;
    vector<float> left,right;
    int spine=0;
    double ink=0;
    // Clip each edge to the entire scan band, including the clearance dilation.
    Profile(const vector<Pt>&src,double r,double a,double offset=0):theta(a){
        vector<Pt> v;
        double c=cos(a),s=sin(a),top=-1e30;
        ax=ay=1e30;width=-1e30;
        for(auto u:src){
            Pt p{c*u.x-s*u.y,c*u.y+s*u.x};
            ax=min(ax,p.x-r);ay=min(ay,p.y-r);
            width=max(width,p.x+r);top=max(top,p.y+r);
            v.push_back(p);
        }
        width-=ax;
        ay-=offset;
        int len=ceil((top-ay+G)/dy-1e-11);
        left.assign(len,1e10);right.assign(len,-1e10);
        auto mark=[&](int j,double x,double z){
            left[j]=min(left[j],float(x-ax));
            right[j]=max(right[j],float(z-ax+G));
        };
        if(r){
            for(int j=0;j<len;++j){
                double d=max({0.,ay+j*dy-G,-ay-(j+1)*dy});
                double w=sqrt(max(0.,r*r-d*d));
                mark(j,-w,w);
            }
        }else{
            Pt p=v.back();
            for(auto t:v){
                Pt l=p,h=t;p=t;if(l.y>h.y)swap(l,h);
                double k=h.y==l.y?0:(h.x-l.x)/(h.y-l.y);
                for(int j=max(0,int((l.y-ay)/dy));j<len && ay+j*dy<=h.y+G+1e-9;j++){
                    double x=l.x+k*max(0.,ay+j*dy-G-l.y);
                    double z=h.x-k*max(0.,h.y-ay-(j+1)*dy);
                    mark(j,min(x,z),max(x,z));
                }
            }
        }
        for(int j=0;j<len;++j){
            if(left[j]>right[j] && j>0){left[j]=left[j-1];right[j]=right[j-1];}
            ink+=right[j];
            if(right[j]-left[j]>right[spine]-left[spine])spine=j;
        }
    }
};
struct Move{
    const Profile* p=nullptr;
    double score=1e30,x=0;
    int row=0;
};
// For repeated identical pieces the frontier only moves right. Reuse the
// configuration-space boundary and update just the rows affected by put().
struct Boundary {
    const Profile* profile=nullptr;
    float x[N];
};
struct Field{
    // Each row stores the complement of all forbidden x intervals.
    vector<pair<float,float>> free[N];
    float front[N]={},hole[N]={};
    double sum[N+1]={};
    double limit;
    explicit Field(double limit):limit(limit){for(auto& r:free)r.emplace_back(0,limit+G);}
    void put(const Profile& p,int y,double x){
        for(int k=0;k<int(p.left.size());k++){
            int j=k+y;if(j<0||j>=N)continue;
            float l=x+p.left[k],h=x+p.right[k];
            auto &r=free[j];
            auto it=lower_bound(r.begin(),r.end(),l,[](auto u,float v){return u.second<=v;});
            while(it!=r.end() && it->first<h){
                auto [a,b]=*it;
                if(a<l){
                    it->second=l; ++it;
                    if(b>h){r.insert(it,{h,b});break;}
                }else if(h<b){it->first=h;break;}
                else it=r.erase(it);
            }
            front[j]=max(front[j],h);
            hole[j]=0;
            for(auto [a,b]:r)if(b<=front[j]+.001f)hole[j]=max(hole[j],b-a);
        }
    }
    void prepare(){for(int i=0;i<N;i++)sum[i+1]=sum[i]+front[i];}
    void probe(const Profile&p,Move&best,double scale,double weight,double band,double cost,double angle,
               double align,int spacing,bool pockets,Boundary* cached=nullptr,int first=0,int end=N){
        int h=p.left.size(),last=N-h;if(last<0||p.width>W)return;
        float scratch[N];
        float* dx=cached?cached->x:scratch;
        if(!cached || cached->profile!=&p){
            if(cached)cached->profile=&p;
            fill(dx,dx+last+1,0.f);
            first=0;end=N;
        }
        for(int j=0;j<h;j++){
            auto a=p.left[j];
            for(int i=max(0,first-j);i<min(last+1,end-j);i++)dx[i]=max(dx[i],front[i+j]-a);
        }
        double turn=align*(1-cos(p.theta-angle))*scale;
        for(int i=0;i<=last;++i){
            double x=dx[i];
            if(x+p.width>limit+1e-8)continue;
            double spent=(h*x+p.ink-sum[i+h]+sum[i])*dy;
            double score=spent/scale+weight*(x+.45*p.width)+turn+.45*max(0.,x+p.width-W);
            if(band>=0)score+=cost*abs(i*dy-band);
            if(spacing>0)score+=.5*abs(remainder(double(i),double(spacing)));
            if(score<best.score)best={&p,score,x,i};
        }
        if(!pockets)return;
        int a=p.spine;
        float span=p.right[a]-p.left[a];
        for(int i=0;i<=last;++i){
            if(hole[i+a]<span)continue;
            for(auto [lo,hi]:free[i+a]){
                if(hi-lo<span||hi>front[i+a]+.001f)continue;
                double x=max(0.,double(lo-p.left[a]));
                double xmax=min(limit-p.width,double(hi-p.right[a]));
                while(x<=xmax && weight*(x+.45*p.width)<best.score){
                    double jump=x,added=0;
                    for(int j=0;j<h;j++){
                        int k=(j%2? h-1-j/2:j/2);
                        double l=x+p.left[k],r=x+p.right[k];
                        auto &v=free[i+k];
                        auto it=lower_bound(v.begin(),v.end(),r,[](auto u,double b){return u.second<b;});
                        if(it==v.end()){jump=1e20;break;}
                        if(it->first>l+1e-6){jump=max(x+.001,it->first-double(p.left[k]));break;}
                        added+=max(0.,r-front[i+k]);
                    }
                    if(jump>x){x=jump;continue;}
                    double score=added*dy/scale+weight*(x+.45*p.width);
                    if(score<best.score)best={&p,score,x,i};
                    break;
                }
            }
        }
    }
};
struct Cell {vector<int> edges;double lower=0;};
struct LocalGrid {
    int cols=0,rows=0;
    double x0,y0,sign,step;
    vector<Cell> cells;
};
struct Library{
    vector<LocalGrid> grids;
    vector<vector<Pt>> shapes;
    vector<double> radii;
    map<pair<int,double>,Profile> cache;
    map<int,Field> checkpoints;
    const Profile& get(int i,double a){
        return cache.try_emplace(make_pair(i,a),shapes[i],radii[i],a).first->second;
    }
};
}
#include "slide.h"
#include "obstacles.h"
#include "joint.h"
extern "C" {
void *create(int n,const int* counts,const double*r,const Pt* pts){
    auto lib=new Library;
    lib->grids.resize(n);
    for(int i=0;i<n;i++){
        lib->shapes.emplace_back(pts,pts+counts[i]);pts+=counts[i];
        lib->radii.push_back(r[i]);
    }
    return lib;
}
void release(void *obj){delete static_cast<Library*>(obj);}
int extend(void *obj,int m,Pose* poses,int n,const double* plan,const double* angles,int pitch,
           double deadline,int pockets,int lookahead,int* failed,double limit,int prev,int save){
    Library& lib=*static_cast<Library*>(obj);
    auto prior=lib.checkpoints.find(prev);
    Field fld=prior==lib.checkpoints.end()?Field(limit):prior->second;
    for(int j=prior==lib.checkpoints.end()?0:m;j<m;j++){
        auto v=poses[j];int i=v.id;
        Profile rot(lib.shapes[i],lib.radii[i],v.a);
        double s=max(0.,(v.y+rot.ay)/dy);
        int row=floor(s+1e-9);
        double offset=(s-row)*dy;
        if(abs(offset)>1e-7)rot=Profile(lib.shapes[i],lib.radii[i],v.a,offset);
        fld.put(rot,row,v.x+rot.ax);
    }
    vector<int> seq(n);
    for(int j=0;j<n;j++)seq[j]=j;
    int placed=m;
    Boundary cache[8];
    int first=0,end=N;
    const bool repeated=lookahead==1 && save>=0 && pitch<=8;
    for(int j=0;j<n && now()<deadline;j++){
        fld.prepare();
        Move best;int take=j;
        for(int q=j;q<min(n,j+lookahead);q++){
            int ix=seq[q];auto z=plan+ix*9;int i=z[0];
            if(failed[i] || (q>j && i==plan[seq[j]*9]))continue;
            if(repeated)for(int u=int(z[1]);u<8;++u)cache[u].profile=nullptr;
            Move candidate;
            for(int u=0;u<int(z[1]);u++){
                if(now()>=deadline)return placed;
                const auto &p=lib.get(i,angles[ix*pitch+u]);
                fld.probe(p,candidate,z[2],z[3],z[4],z[5],z[6],z[7],int(z[8]),pockets,
                          repeated?cache+u:nullptr,first,end);
            }
            if(!candidate.p){failed[i]=1;continue;}
            // Compare partial two-piece cells. Roll back the first contact before the next branch.
            if(lookahead==3 && j+1<n && q<j+2 && (q!=j || plan[seq[j+1]*9]!=z[0])){
                int alt=seq[q==j?j+1:j];
                const double* other=plan+alt*9;
                auto &pp=*candidate.p;
                float saved[N];
                for(int u=0;u<int(pp.right.size());u++){
                    int r=candidate.row+u;
                    saved[r]=fld.front[r];
                    fld.front[r]=max(saved[r],float(candidate.x+pp.right[u]));
                }
                fld.prepare();
                Move next;
                for(int u=0;u<int(other[1]);u++)
                    fld.probe(lib.get(int(other[0]),angles[alt*pitch+u]),next,other[2],other[3],
                              other[4],other[5],other[6],other[7],int(other[8]),false);
                candidate.score+=next.p?.45*next.score:W;
                for(int u=candidate.row;u<candidate.row+int(pp.right.size());u++)fld.front[u]=saved[u];
                fld.prepare();
            }
            candidate.score+=.22*(q-j)*z[2];
            if(candidate.score<best.score){best=candidate;take=q;}
        }
        if(!best.p)continue;
        swap(seq[j],seq[take]);
        auto &p=*best.p;
        fld.put(p,best.row,best.x);
        first=best.row;end=best.row+int(p.left.size());
        poses[placed++]={plan[seq[j]*9],best.x-p.ax,best.row*dy-p.ay,p.theta};
    }
    if(save>=0)lib.checkpoints.insert_or_assign(save,std::move(fld));
    return placed;
}
}
