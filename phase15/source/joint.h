// Joint Repair objective only. A zero gradient never certifies a placement.
namespace {
inline double closest(Pt p,Pt u,Pt v,Pt& z,double& t){
    double dx=u.x-v.x,dy=u.y-v.y;
    double den=dx*dx+dy*dy;
    t=den?clamp(((p.x-v.x)*dx+(p.y-v.y)*dy)/den,0.,1.):0.;
    z={v.x+t*dx,v.y+t*dy};
    double xx=p.x-z.x,yy=p.y-z.y;
    return xx*xx+yy*yy;
}
void prepare_grid(LocalGrid& grid,const vector<Pt>& vertices) {
    if(grid.cols)return;
    double x0=1e30,y0=1e30,x1=-1e30,y1=-1e30,area=0;
    Pt prev=vertices.back();
    for(Pt u:vertices){
        x0=min(x0,u.x);x1=max(x1,u.x);y0=min(y0,u.y);y1=max(y1,u.y);
        area+=prev.x*u.y-prev.y*u.x;prev=u;
    }
    grid.sign=area>=0?1.:-1.;
    grid.step=max(6.,max(x1-x0,y1-y0)/96.);
    grid.x0=x0-2*grid.step;grid.y0=y0-2*grid.step;
    grid.cols=int((x1-x0)/grid.step)+5;grid.rows=int((y1-y0)/grid.step)+5;
    grid.cells.resize(grid.rows*grid.cols);
}
// Distance to each segment is 1-Lipschitz. An edge farther than the
// center minimum plus two cell radii cannot win anywhere in this cell.
const Cell* shortlist(LocalGrid& g,const vector<Pt>& v,Pt p) {
    int x=int(floor((p.x-g.x0)/g.step)),y=int(floor((p.y-g.y0)/g.step));
    if(x<0||x>=g.cols||y<0||y>=g.rows)return nullptr;
    Cell& cell=g.cells[x+y*g.cols];
    if(!cell.edges.empty())return &cell;
    Pt center{g.x0+(x+.5)*g.step,g.y0+(y+.5)*g.step},z,prev=v.back();
    vector<double> dist;
    double t,best=1e40;
    bool inside=false;
    for(Pt u:v){
        if((prev.y>center.y)!=(u.y>center.y) &&
           center.x<prev.x+(center.y-prev.y)*(u.x-prev.x)/(u.y-prev.y))inside=!inside;
        dist.push_back(sqrt(closest(center,u,prev,z,t)));
        best=min(best,dist.back());prev=u;
    }
    cell.lower=inside?0.:best-.708*g.step;
    for(int j=0;j<int(v.size());j++)if(dist[j]<=best+1.416*g.step)cell.edges.push_back(j);
    return &cell;
}
struct Body {
    vector<Pt> pts;
    const vector<Pt>* local;
    LocalGrid* grid;
    double c,s;
    double x,y,r,inv,lo=1e20,hi=-1e20,bot=1e20,top=-1e20;
    double *g;
    void force(Pt p,double fx,double fy) const {
        g[0]+=fx;g[1]+=fy;
        g[2]+=((p.x-x)*fy-(p.y-y)*fx)*inv;
    }
};
double vertices_against(const Body& a,const Body& b,double gap){
    double loss=0;
    for(Pt p:a.pts){
        if(p.x<b.lo-gap || p.x>b.hi+gap || p.y<b.bot-gap || p.y>b.top+gap)continue;
        double best=1e40;
        Pt q{};
        double x=p.x-b.x,y=p.y-b.y;
        const Cell* cell=b.pts.size()>6?shortlist(*b.grid,*b.local,{b.c*x+b.s*y,b.c*y-b.s*x}):nullptr;
        if(cell && cell->lower>=gap)continue;
        double side=0;
        bool endpoint=false;
        for(int k=0;k<int(cell?cell->edges.size():b.pts.size());++k){
            int j=cell?cell->edges[k]:k;
            Pt u=b.pts[j],v=j?b.pts[j-1]:b.pts.back(),z;
            double t,d=closest(p,u,v,z,t);
            if(d<best){
                best=d;q=z;endpoint=t<=0. || t>=1.;
                side=((u.x-v.x)*(p.y-v.y)-(u.y-v.y)*(p.x-v.x))*b.grid->sign;
            }
        }
        bool inside=side>0.;
        if(endpoint){
            inside=false;
            Pt prev=b.pts.back();
            for(Pt u:b.pts){
                if((u.y>p.y)!=(prev.y>p.y) && p.x<prev.x+(p.y-prev.y)*(u.x-prev.x)/(u.y-prev.y))inside=!inside;
                prev=u;
            }
        }
        if(!inside && best>=gap*gap)continue;
        double d=sqrt(best),delta=gap+(inside?d:-d);
        double w=(inside?1:-1)*delta/max(1e-12,d);
        double fx=w*(p.x-q.x),fy=w*(p.y-q.y);
        a.force(p,fx,fy);b.force(q,-fx,-fy);
        loss+=.5*delta*delta;
    }
    return loss;
}
}
extern "C" double contact_energy(void* ptr,int n,const int* ids,const double* inv,
                                const double* state,double* grad,double length,double gap){
    auto& lib=*static_cast<Library*>(ptr);
    vector<Body> bodies(n);
    fill(grad,grad+n*3,0.);
    double loss=0.;
    for(int j=0;j<n;j++){
        int id=ids[j];
        Body& b=bodies[j];
        b.x=state[3*j];b.y=state[3*j+1];b.r=lib.radii[id];b.inv=inv[j];b.g=grad+3*j;
        double a=state[3*j+2]*inv[j],c=cos(a),s=sin(a);
        b.grid=&lib.grids[id];b.local=&lib.shapes[id];b.c=c;b.s=s;
        prepare_grid(*b.grid,*b.local);
        b.pts.reserve(lib.shapes[id].size());
        for(Pt v:lib.shapes[id]){
            Pt p{b.x+c*v.x-s*v.y,b.y+s*v.x+c*v.y};
            b.pts.push_back(p);
            b.lo=min(b.lo,p.x);b.hi=max(b.hi,p.x);
            b.bot=min(b.bot,p.y);b.top=max(b.top,p.y);
            double r=b.r+.002;
            double dx=min(0.,p.x-r)+max(0.,p.x+r-length);
            double dy=min(0.,p.y-r)+max(0.,p.y+r-H);
            if(dx||dy){b.force(p,dx,dy);loss+=.5*(dx*dx+dy*dy);}
        }
    }
    sort(bodies.begin(),bodies.end(),[](const Body&a,const Body&b){return a.lo-a.r<b.lo-b.r;});
    for(int j=0;j<n;j++){
        const auto& a=bodies[j];
        for(int k=j+1;k<n;k++){
            const auto& b=bodies[k];
            double d=gap+a.r+b.r;
            if(b.lo>a.hi+d)break;
            if(b.bot>a.top+d || a.bot>b.top+d)continue;
            loss+=vertices_against(a,b,d)+vertices_against(b,a,d);
        }
    }
    return loss;
}
