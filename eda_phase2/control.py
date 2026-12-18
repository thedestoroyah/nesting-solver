from common import *
from synthetic import validate,folder
def run():
    for f in sorted(folder.glob('*.layout')):
        name=f.stem.rsplit('_',1)[0]
        if f.stem.endswith('_mixed_radius'):name=f.stem[:-13]
        P=json.loads((folder/(name+'.json')).read_bytes())['pieces']
        items=json.loads(f.read_bytes())['placements']
        n=len(set(t['set_id'] for t in items))
        placed=[]
        for p in P:
            block=[r for r in items if r['piece_id']==p['id']]
            assert [r['set_id'] for r in block]==list(np.repeat(np.arange(n)+1,p['quantity']))
            placed.append([complex(*r['center']) if 'center' in r else tocomplex(r['vertices']) for r in block])
        validate(P,n,placed)
    p=json.loads((folder/'tight.json').read_bytes())['pieces']
    v=tocomplex(p[0]['vertices'])
    validate(p,1,[[v,v+750.5j]])
    (folder/'tight_witness.layout').write_text(json.dumps(dict(placements=[dict(piece_id=p[0]['id'],set_id=1,vertices=xy(a).tolist()) for a in [v,v+750.5j]])))
    N=old('shape_neighbors').query('pool=="cross" and not mirror')
    H=old('shape_clusters')
    B=read('pieces')
    rng=np.random.default_rng(2026)
    z=[tocomplex(p['vertices']) for f in paths for p in load(f.name)]
    out=[]
    for n,g in B.groupby('vertices'):
        candidates=g.index[H.split[g.index]=='train']
        for i in g.index[H.split[g.index]=='valid']:
            a=z[i]-z[i].mean()
            idx=rng.choice(candidates,8,replace=False)
            def delta(j):
                u=z[j]-z[j].mean()
                cross=np.fft.ifft(np.fft.fft(a)*np.fft.fft(u).conj())
                shift=np.argmax(abs(cross))
                return abs(a-np.roll(u,shift)*cross[shift]/np.vdot(u,u)).max()/B.diameter[i]
            out.append(dict(i=i,random_best=min(delta(j) for j in idx)))
    save(N.merge(pd.DataFrame(out),on='i'),'scale_control')
    sample=old('dataset_statistics').groupby('stress').sample(6,random_state=2026).file
    output=[]
    for f in sample:
        P=load(f)
        n,A,pl=solve(P,np.array([p['quantity'] for p in P]),'pairs')
        polygons=np.array([s.Polygon(xy(v)) for _,vs in pl for v in vs])
        t=clock()
        i,j=np.triu_indices(len(polygons),1)
        gaps=s.distance(polygons[i],polygons[j])
        all_time=clock()-t
        t=clock()
        i2,j2=s.STRtree(polygons).query(s.box(*(s.bounds(polygons)+[-1,-1,1,1]).T))
        selected=i2<j2
        remain=s.distance(polygons[i2[selected]],polygons[j2[selected]])
        spatial=clock()-t
        assert gaps.min()>=1 and remain.min()>=1
        output.append(dict(file=f,placed=len(polygons),all_pairs=len(i),candidates=len(remain),brute_s=all_time,index_s=spatial))
    save(output,'index_control')
if __name__=='__main__':run()
