"""Rigid poses (type, anchor x, anchor y, radians). Coordinates are always in mm."""
import json,math
from collections import Counter
import numpy as np
import shapely as sh

W,H=6000.,1500.
EPS=1e-6

def rotate(points,a):
    c,s=math.cos(a),math.sin(a)
    return points@np.array([[c,s],[-s,c]])

def require(test,message):
    if not test:raise ValueError(message)

class Pieces:
    def __init__(self,data):
        require((data['L'],data['W'])==(W,H),'sheet dimensions')
        self.p=data['pieces']
        self.ids={p['id']:i for i,p in enumerate(self.p)}
        require(len(self.ids)==len(self.p),'piece IDs')
        self.q=np.array([p['quantity'] for p in self.p],int)
        require(len(self.q)>0 and np.all(self.q>0),'quantity')
        self.r=np.array([p.get('radius',0.) for p in self.p],float)
        self.local=[];areas=[]
        for p,r in zip(self.p,self.r):
            if r:
                self.local.append(np.zeros((1,2)));areas.append(math.pi*r*r)
            else:
                v=np.asarray(p['vertices'],dtype=float)
                self.local.append(v-v.mean(axis=0));areas.append(sh.Polygon(v).area)
        self.area=np.array(areas)
        self.unit=float(self.area@self.q)
        self.area_upper=self.bound=math.floor(W*H/self.unit)
        self.reach=np.array([np.linalg.norm(v,axis=1).max() for v in self.local])+self.r
        self.collision_s=0.;self.checks=0
        self.desc=[]
        for i,v in enumerate(self.local):
            if self.r[i]:
                self.desc.append(None);continue
            shape=sh.Polygon(v)
            hull=shape.convex_hull
            edges=np.diff(sh.get_coordinates(hull),axis=0)
            directions=edges/np.linalg.norm(edges,axis=1)[:,None]
            thin=np.ptp(v@np.column_stack((-directions[:,1],directions[:,0])).T,axis=0)
            axis=directions[thin.argmin()]
            chord=np.ptp(v@axis)
            vec=np.linalg.eigh(v.T@v)[1][:,-1]
            e=np.roll(v,-1,axis=0)-v
            period=2*math.pi
            for k in range(1,len(v)//2+1):
                if len(v)%k:continue
                t=2*math.pi*k/len(v)
                if any(np.max(np.abs(rotate(v,t)-np.roll(v,k*s,axis=0)))<1e-9 for s in (1,-1)):
                    period=t;break
            turn=rotate(e,-math.atan2(axis[1],axis[0]))
            self.desc.append(dict(hull=hull,concavity=1-shape.area/hull.area,
                convex=shape.equals(hull),orthogonal=bool(np.all(np.min(abs(turn),axis=1)<1e-8)),
                principal=-math.atan2(vec[1],vec[0]),period=period,
                angle=-math.atan2(axis[1],axis[0]),long=chord,short=thin.min(),
                min_width=thin.min(),thin=chord>10*thin.min(),
                edges=[-math.atan2(y,x) for x,y in e[np.argsort(-np.linalg.norm(e,axis=1))]]))
    def tighten(self):
        # A disk inside each polygon can only weaken a point-packing bound.
        strips=0.;radii=[]
        for i,(d,q) in enumerate(zip(self.desc,self.q)):
            r=self.r[i]
            if d:
                if d['min_width']>H+EPS or d['long']>math.hypot(W,H)+EPS:self.bound=0
                g=sh.Polygon(self.local[i])
                r=g.representative_point().distance(g.boundary)
                # A full rectangle with this span crosses the centre line on both long sides.
                L,B=d['long'],d['short']
                if d['convex'] and d['orthogonal'] and abs(g.area-L*B)<1e-7 and math.sqrt(max(0,L**2-H**2))>W/2+B+EPS:
                    strips+=q*(B+1-EPS)
            radii.append(max(0.,r-EPS))
        if strips:self.bound=min(self.bound,math.floor((H+1+EPS)/strips))
        for r in set(radii):
            if not r:continue
            q=sum(n for n,a in zip(self.q,radii) if a>=r)
            w,h=W-2*r,H-2*r
            if h<0:self.bound=0;break
            pitch=2*r+1-EPS
            # Oler in the rectangle of feasible centres, scaled to unit separation.
            m=1+(w+h)/pitch+2*w*h/(math.sqrt(3)*pitch*pitch)
            if h<pitch:m=min(m,1+w/math.sqrt(pitch**2-h**2))
            self.bound=min(self.bound,int(math.floor(m+1e-7))//int(q))
    def vertices(self,pose):
        i,x,y,a=pose
        return rotate(self.local[i],a)+[x,y]
    def geom(self,pose):
        return sh.Point(pose[1:3]) if self.r[pose[0]] else sh.Polygon(self.vertices(pose))
    def limits(self,i,a):
        z=rotate(self.local[i],a)
        return self.r[i]-z.min(axis=0),np.array([W,H])-self.r[i]-z.max(axis=0)
    def project(self,pose):
        i,x,y,a=pose
        lo,hi=self.limits(i,a)
        if np.any(lo>hi+1.e-8):return None
        x,y=np.clip([x,y],lo,hi)
        return i,float(x),float(y),float(a)
    def encode(self,layout):
        used=Counter();rows=[]
        for pose in layout:
            i=pose[0];k=1+used[i]//int(self.q[i]);used[i]+=1
            pts=['[%.11f,%.11f]'%(x,y) for x,y in self.vertices(pose)]
            shape='"center":'+pts[0] if self.r[i] else '"vertices":['+','.join(pts)+']'
            rows.append('{"set_id":%d,"piece_id":%s,%s}'%(k,json.dumps(self.p[i]['id']),shape))
        return ('{"placements":['+','.join(rows)+']}').encode()
    def check(self,raw):
        doc=json.loads(raw)
        require(set(doc)=={'placements'} and isinstance(doc['placements'],list),'JSON')
        groups={};geoms=[];radii=[]
        for item in doc['placements']:
            i=self.ids[item['piece_id']];k=item['set_id'];r=self.r[i]
            field='center' if r else 'vertices'
            require(set(item)=={'set_id','piece_id',field} and type(k)==int and k>0,'placement')
            groups.setdefault(k,Counter())[i]+=1
            z=np.asarray(item[field])
            require(z.dtype.kind in 'iuf' and np.isfinite(z).all(),'coordinate')
            if r:
                require(z.shape==(2,),'center')
                shape=sh.Point(z)
            else:
                src=self.local[i]
                require(z.shape==src.shape,'vertex count')
                m=z.mean(axis=0)
                u=src.T@(z-m)
                a=math.atan2(u[0,1]-u[1,0],u[0,0]+u[1,1])
                fit=rotate(src,a)+m
                require(np.linalg.norm(fit-z,axis=1).max()<=EPS,'non-rigid or reordered')
                shape=sh.Polygon(fit)
            geoms.append(shape);radii.append(r)
        if not groups:return 0
        require(set(groups)==set(range(1,len(groups)+1)),'set IDs')
        expected=Counter(dict(enumerate(self.q)))
        require(all(c==expected for c in groups.values()),'incomplete set')
        g=np.asarray(geoms);r=np.asarray(radii)
        low=sh.bounds(g)[:,:2]-r[:,None];high=sh.bounds(g)[:,2:]+r[:,None]
        require(low.min()>=-EPS and (high<=[W+EPS,H+EPS]).all(),'out of sheet')
        tree=sh.STRtree(sh.box(low[:,0],low[:,1],high[:,0],high[:,1]))
        for start in range(0,len(g),512):
            a=low[start:start+512]-1;b=high[start:start+512]+1
            i,j=tree.query(sh.box(a[:,0],a[:,1],b[:,0],b[:,1]))
            i+=start
            keep=i<j;i,j=i[keep],j[keep]
            require(np.all(sh.distance(g[i],g[j])>=1+r[i]+r[j]-EPS),'gap')
        return len(groups)
