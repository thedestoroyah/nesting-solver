// Horizontal sections of the forbidden translations of a moving profile.
// A sweep minimizes the cost of the simultaneous blockers. This is a shortlist
// only: the original contours and true circle radii decide every accepted move.
extern "C" int obstacles(void *ptr,int n,const Pose *poses,const double *cost,
                         int type,double angle,int stride,double end,double *out){
    auto& lib=*static_cast<Library*>(ptr);
    const auto& b=lib.get(type,angle);
    int last=N-int(b.left.size());
    double stop=W-b.width;
    if(last<0 || stop<0)return 0;
    struct Ob{int row;double x;const Profile* shape;};
    vector<Profile> shifts;shifts.reserve(n);
    vector<Ob> obs;
    for(int j=0;j<n;++j){
        auto v=poses[j];int id=int(v.id);
        const Profile* a=&lib.get(id,v.a);
        double y=v.y+a->ay;
        int row=int(floor(y/dy+1e-8));
        if(abs(y-row*dy)>1e-6){
            shifts.emplace_back(lib.shapes[id],lib.radii[id],v.a,y-row*dy);
            a=&shifts.back();
        }
        obs.push_back({row,v.x+a->ax,a});
    }
    vector<pair<double,double>> events;events.reserve(2*n);
    int cnt=0;
    for(int row=0;row<=last;row+=stride){
        if(now()>=end)break;
        events.clear();
        double score=0;
        for(int j=0;j<n;j++){
            auto& o=obs[j];int d=row-o.row;
            auto& a=*o.shape;
            int s=max(0,-d),t=min(int(b.left.size()),int(a.left.size())-d);
            if(s>=t)continue;
            double lo=1e15,hi=-1e15;
            for(int k=s;k<t;k++){
                lo=min(lo,double(a.left[k+d]-b.right[k]));
                hi=max(hi,double(a.right[k+d]-b.left[k]));
            }
            lo+=o.x-.001;hi+=o.x+.001;
            if(hi<0 || lo>stop)continue;
            if(lo<=0)score+=cost[j];else events.emplace_back(lo,cost[j]);
            if(hi<=stop)events.emplace_back(hi,-cost[j]);
        }
        sort(events.begin(),events.end());
        double best=score,x=0;
        for(auto [pos,delta]:events){
            score+=delta;
            if(delta<0 && score<best-1e-7){best=score;x=pos;}
        }
        out[cnt*3]=x-b.ax;out[cnt*3+1]=row*dy-b.ay;out[cnt*3+2]=best;
        cnt++;
    }
    return cnt;
}
