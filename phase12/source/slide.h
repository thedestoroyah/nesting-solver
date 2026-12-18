// Continuous contact repair for a joint inventory. Poses use the original anchors.
namespace {
struct Slice {
    vector<Pt> points;
    double lo=1e30,hi=-1e30,bottom=1e30,top=-1e30,r;
    Slice(const Library& lib,Pose v,bool vertical):r(lib.radii[int(v.id)]){
        double c=cos(v.a),s=sin(v.a);
        for(auto p:lib.shapes[int(v.id)]){
            Pt a{p.x*c-p.y*s,p.x*s+p.y*c};
            if(vertical)swap(a.x,a.y);
            points.push_back(a);
            lo=min(lo,a.x-r);hi=max(hi,a.x+r);
            bottom=min(bottom,a.y-r);top=max(top,a.y+r);
        }
    }
};
// Support of the forbidden translations along a single line. At fixed
// transverse separation a maximum is attained at an endpoint of either edge.
double support(const Slice& a,const Slice& b,double shift){
    double gap=1.002+a.r+b.r,best=-1e30;
    auto scan=[&](const Slice& u,const Slice& v,double off,double sign){
        Pt prev=v.points.back();
        for(Pt e:v.points){
            Pt l=prev,h=e;prev=e;
            if(l.y>h.y)swap(l,h);
            l.y+=off;h.y+=off;
            if(l.y>u.top+gap || h.y<u.bottom-gap)continue;
            double k=h.y==l.y?0:(h.x-l.x)/(h.y-l.y);
            double t=-sign*gap*k/hypot(1.,k);
            for(Pt p:u.points){
                if(p.y<l.y-gap || p.y>h.y+gap)continue;
                double y=clamp(p.y+t,l.y,h.y);
                double x=h.y==l.y?(sign>0?min(l.x,h.x):max(l.x,h.x)):l.x+k*(y-l.y);
                best=max(best,sign*(p.x-x)+sqrt(max(0.,gap*gap-(y-p.y)*(y-p.y))));
            }
        }
    };
    scan(a,b,shift,1);scan(b,a,-shift,-1);
    return best;
}
bool slide(vector<double>& x,vector<double>& y,const vector<Slice>& shape,
           double length,double height,bool reverse,bool diagonal,double deadline){
    int n=x.size();
    vector<int> order(n);iota(order.begin(),order.end(),0);
    sort(order.begin(),order.end(),[&](int a,int b){return reverse?x[a]>x[b]:x[a]<x[b];});
    for(int i:order){
        const auto& p=shape[i];
        double best=x[i],by=y[i];
        for(double step:{0.,-.25,.25,-1.,1.,-4.,4.,-12.,12.}){
            if(now()>=deadline)return false;
            if(step && !diagonal)break;
            double cy=y[i]+step;
            if(cy+p.bottom<0 || cy+p.top>height)continue;
            double low=-p.lo,high=length-p.hi;
            if(reverse)low=max(low,best);else high=min(high,best);
            // Tighten the interval against the nearest blocker before distant edges.
            for(auto it=order.rbegin();it!=order.rend();++it){
                int j=*it;
                if(low>high)break;
                if(i==j)continue;
                const auto& q=shape[j];
                double off=y[j]-cy;
                if(off+q.bottom>p.top+G || off+q.top<p.bottom-G ||
                   low+p.lo>x[j]+q.hi+G || high+p.hi<x[j]+q.lo-G)continue;
                if(reverse){
                    double h=x[j]-support(p,q,off);
                    if(h>=low)high=min(high,h);
                    else low=max(low,x[j]+support(q,p,-off));
                }else{
                    double l=x[j]+support(q,p,-off);
                    if(l<=high)low=max(low,l);
                    else high=min(high,x[j]-support(p,q,off));
                }
            }
            if(low<=high && (reverse?high>best:low<best)){
                best=reverse?high:low;by=cy;
            }
        }
        x[i]=best;y[i]=by;
    }
    return true;
}
}
// Exact contact on a fixed transverse section, including all opposing edges.
extern "C" double after(void* obj,int n,const Pose* fixed,Pose* q,int vertical){
    const auto& lib=*static_cast<Library*>(obj);
    Slice b(lib,*q,vertical);
    double result=-b.lo;
    for(int j=0;j<n;j++){
        auto u=fixed[j];
        double dy=vertical?q->x-u.x:q->y-u.y;
        Slice a(lib,u,vertical);
        if(dy+b.bottom>a.top+G || dy+b.top<a.bottom-G)continue;
        result=max(result,(vertical?u.y:u.x)+support(a,b,dy));
    }
    return result;
}
extern "C" int squeeze(void* obj,int n,Pose* poses,double deadline,double* lengths){
    const auto& lib=*static_cast<Library*>(obj);
    vector<double> x(n),y(n);
    vector<Slice> horiz,vert;
    double span=0;
    for(int i=0;i<n;i++){
        x[i]=poses[i].x;y[i]=poses[i].y;
        horiz.emplace_back(lib,poses[i],false);
        vert.emplace_back(lib,poses[i],true);
        span=max(span,x[i]+horiz[i].hi);
    }
    lengths[0]=lengths[1]=span;
    for(int pass=0;pass<6;pass++){
        bool reverse=pass>=2 && pass%2==0;
        if(pass && !slide(y,x,vert,H,span,pass%2==0,false,deadline))break;
        if(!slide(x,y,horiz,span,H,reverse,pass>=3,deadline))break;
        double lo=1e30,hi=-1e30;
        for(int i=0;i<n;i++){
            lo=min(lo,x[i]+horiz[i].lo);hi=max(hi,x[i]+horiz[i].hi);
        }
        for(double& z:x)z-=lo;
        span=hi-lo;
        lengths[1]=min(lengths[1],span);
        if(span<=W+1e-9){
            for(int i=0;i<n;i++){poses[i].x=x[i];poses[i].y=y[i];}
            return pass+1;
        }
    }
    return 0;
}
