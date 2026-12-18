from common import *
from docx import Document
from PIL import Image
import re
def run():
    d=old('dataset_statistics')
    assert all(hashlib.sha256((root/f).read_bytes()).hexdigest()==h for f,h in zip(d.file,d.sha256))
    P=read('pockets')
    B=read('pieces')
    assert len(P)==35167 and (P.guests>=1).sum()==5223 and (P.guests>=2).sum()==2012
    assert (P.safe_area<=P.area+1e-6).all()
    assert (P.safe_rect_area<=P.safe_area+1.e-6).all()
    visits=[]
    for f,g in read('pocket_placements').groupby('file'):
        data={p['id']:p for p in load(f)}
        for (pid,num),q in g.groupby(['piece_id','pocket']):
            host=s.Polygon(data[pid]['vertices'])
            guests=[]
            for row in q.itertuples():
                z=tocomplex(data[row.guest]['vertices'])
                poly=s.Polygon(xy((z-z[0])*np.exp(1j*np.deg2rad(row.angle))+row.x0+1j*row.y0))
                assert abs(poly.area-row.area)<1e-6
                assert host.distance(poly)>=1-1e-6 and host.convex_hull.buffer(1e-7).covers(poly)
                assert all(poly.distance(other)>=1-1e-6 for other in guests)
                guests.append(poly)
            demand=sorted(q.guest.value_counts().items())
            sets=max(math.ceil((count+int(guest==pid))/data[guest]['quantity']) for guest,count in demand)
            visits.append(dict(file=f,piece_id=pid,pocket=num,min_sets=sets,guests=len(guests)))
    save(visits,'pocket_demand')
    assert len(visits)==5223
    assert len(read('clusters'))==40335 and read('clusters').gap.min()>=1
    assert len(read('contacts'))==77671
    m=read('refine64')
    assert np.all(np.diff(m[['n_1','n_4','n_12','n_32','n_64']],axis=1)>=0)
    assert m.delta_pairs.sum()==468 and (m.delta_pairs>0).sum()==415
    assert np.array_equal(read('sizes').file,d.file)
    assert len(read('bottlenecks'))==1000 and len(read('repairs'))==4000
    assert len(read('synthetic_results'))==39 and len(list(Path('synthetic').glob('*.json')))==14
    doc=Document('EDA_DeepDive_Report.docx')
    assert len(doc.inline_shapes)==10 and len(doc.tables)>=10
    for png in Path('figures').glob('*.png'):Image.open(png).verify()
    for path in Path('.').glob('*.md'):
        raw=path.read_text('utf8')
        assert '\ufffd' not in raw
        for link in re.findall(r'\]\(([^)]+)\)',raw):
            if not link.startswith('https:'):assert Path(link).exists(),link
    print('PASS',len(doc.tables),len(doc.inline_shapes),pd.DataFrame(visits).min_sets.value_counts())
if __name__=='__main__':run()
