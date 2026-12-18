from pathlib import Path
import csv,json,itertools
import numpy as np
from numba import njit
import pandas as pd
import shapely as s

STEP=2.
G=1.00001
@njit(cache=True)
def profile(a):
    m=int(np.ceil((a[:,0].max()+G)/STEP))
    lo=np.full(m,np.inf)
    hi=-lo
    for k in range(len(a)):
        x,y=a[k-1]
        u,v=a[k]
        if u<x: x,y,u,v=u,v,x,y
        for j in range(int(x/STEP),min(m,int((u+G)/STEP)+1)):
            if x==u: l,r=y,v
            else:
                l=y+(v-y)*(max(x,j*STEP-G)-x)/(u-x)
                r=y+(v-y)*(min(u,(j+1)*STEP)-x)/(u-x)
            lo[j]=min(lo[j],l,r)
            hi[j]=max(hi[j],l,r)
    return lo,hi

@njit(cache=True)
def search(hi,lo,w,h,u,v):
    best=(w+G+u)*max(h,v)
    bx,by=w+G,0.
    straight=1e30
    for k in range(-6,7):
        offset=round(((w-u)*.5+k*max(w,u)/12)/STEP)
        y=-1.e9
        for j in range(max(0,offset),min(len(hi),len(lo)+offset)):
            y=max(y,hi[j]-lo[j-offset]+G)
        if y< -1.e8:continue
        x=offset*STEP
        area=(max(w,x+u)-min(0.,x))*(max(h,y+v)-min(0.,y))
        if k==0:straight=area
        if area<best:
            best,bx,by=area,x,y
    return best,bx,by,straight

def rotate(points,deg):
    a=np.array(points)
    c,d=np.cos(np.radians(deg)),np.sin(np.radians(deg))
    b=a@np.array([[c,d],[-d,c]])
    return b-b.min(0)

def run():
    B=pd.read_csv('piece_statistics.csv')
    H=pd.read_csv('shape_clusters.csv')
    with open('pairwise_compatibility.csv','w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('file piece_a piece_b sets_needed mirror_pair angle_a angle_b dx dy gap density density_plain density_0 density_180 density_center area_gain turned staggered hull_overlap smaller_in_hull'.split())
        for k,(file,group) in enumerate(B.groupby('file')):
            p=json.loads((Path('../ITHackathon/train')/file).read_bytes())['pieces']
            rects={}
            for r,t in zip(group.itertuples(),p,strict=True):
                for turn in [0,180]:
                    v=rotate(t['vertices'],r.obb_deg+turn)
                    lo,hi=profile(v)
                    rects[r.Index,turn]=v,lo,hi
            data=[]
            for a,b in itertools.combinations_with_replacement(group.itertuples(),2):
                if a.area<b.area:a,b=b,a
                va,_,hi=rects[a.Index,0]
                w,h=a.obb_long,a.obb_short
                u,v=b.obb_long,b.obb_short
                plain=min((w+G+u)*max(h,v),max(w,u)*(h+G+v))
                options=[search(hi,rects[b.Index,j][1],w,h,u,v) for j in [0,180]]
                turn=180 if options[1][0]<options[0][0]-1.e-7 else 0
                area,x,y,_=options[turn//180]
                if plain<area:
                    area=plain
                    x,y=(0,h+G) if plain==max(w,u)*(h+G+v) else (w+G,0)
                    turn=0
                vb=rects[b.Index,turn][0]+[x,y]
                A=a.area+b.area
                mirrored=H.mirror[a.Index]==H.rigid[b.Index] and H.rigid[a.Index]!=H.rigid[b.Index]
                rec=[file,a.piece_id,b.piece_id,1+int(a.Index==b.Index and a.quantity==1),mirrored,a.obb_deg,b.obb_deg+turn,x,y,
                     A/area,A/plain,A/min(plain,options[0][0]),A/min(plain,options[1][0]),A/min(plain,options[0][3],options[1][3]),
                     1-area/plain,bool(turn),area<plain-1e-7 and abs(x-(w-u)/2)>STEP/2+1e-7]
                data.append((rec,s.Polygon(va),s.Polygon(vb)))
            lines,left,right=zip(*data)
            gap=s.distance(left,right)
            assert gap.min()>=1 and max(z[9] for z in lines)<=1
            ha,hb=s.convex_hull(left),s.convex_hull(right)
            both=s.area(s.intersection(ha,hb))
            pocket=s.area(s.intersection(ha,right))/s.area(right)
            for r,g,o,l in zip(lines,gap,both,pocket):
                writer.writerow(r[:9]+[g]+r[9:]+[o,l])
            if k%200==0:print(k,flush=True)

if __name__=='__main__':run()
