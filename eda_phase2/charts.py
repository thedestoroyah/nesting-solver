from refine import *
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle
plt.rcParams.update({'font.size':10,'axes.titlelocation':'left','axes.titlesize':11,'axes.titleweight':'bold','axes.grid':True,'axes.axisbelow':True,'grid.alpha':.2,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#adbdc7','text.color':'#132f46'})
blue,green,red,gold='#235985','#008378','#cb5529','#f0a749'
out=Path('figures')
out.mkdir(exist_ok=True)
def fig(n=1,h=3.2):return plt.subplots(1,n,figsize=(10,h),layout='constrained')
def savefig(name):
    plt.savefig(out/(name+'.png'),dpi=250,bbox_inches='tight',pad_inches=.12)
    plt.close()
B=read('pieces')
P=read('pockets')
M=read('refine64')
F=read('family_summary')
def vertices(file,pid):
    return tocomplex(next(p['vertices'] for p in load(file) if p['id']==pid))
fig1,axes=plt.subplots(2,4,figsize=(10,4.4),layout='constrained')
for a,kind,label in zip(axes.flat,list(F.family)+['thin'],['Dải cong','Lồi khác','Lõm sâu','Lõm nhẹ','Nhiều hõm','Chữ nhật','Hình thang','Dài hẹp']):
    g=B[B.thin] if kind=='thin' else B[B.family==kind]
    if kind=='trapezoid':g=g[g.aspect<3]
    v=g.iloc[np.argmin(abs(g.area-g.area.median()))]
    z=vertices(v.file,v.piece_id)*np.exp(1j*np.radians(v.obb_deg))
    a.fill(*xy(z).T,color=blue if v.convex else green)
    a.set_title(f'{label}\n{v.file[4:10]} · {v.piece_id}',fontsize=10)
    a.set_aspect('equal',adjustable='datalim');a.axis('off')
savefig('families')
f,ax=fig(2)
ax[0].scatter(B.min_width,B.obb_long,s=6,c=B['size'],cmap='viridis',alpha=.45)
ax[0].set(xscale='log',yscale='log',xlabel='Bề rộng Feret nhỏ nhất (mm)',ylabel='Cạnh dài OBB (mm)',title='Bốn cụm kích thước')
h=read('sizes')
for i,c in enumerate([blue,green,red],1):ax[1].plot(np.sort(h['top'+str(i)])*100,np.arange(1,1001)/10,c=c,label=f'Top {i}')
ax[1].set(xlabel='Tỷ trọng vật liệu (%)',ylabel='Tỷ lệ file tích lũy (%)',title='Mức tập trung theo loại')
ax[1].legend()
savefig('size')
f,ax=fig(2,3.25)
r=P[P.guests==4].nlargest(1,'used').iloc[0]
base=vertices(r.file,r.piece_id)
rot=1j
a=ax[0]
a.fill(*xy(base*rot).T,color=blue)
hull=s.Polygon(xy(base*rot)).convex_hull
a.plot(*hull.exterior.xy,color=blue,ls='--',lw=.8)
fits=read('pocket_placements')
for x in fits[(fits.file==r.file)&(fits.piece_id==r.piece_id)&(fits.pocket==r.pocket)].itertuples():
    z=vertices(x.file,x.guest)
    z=(z-z[0])*np.exp(1j*np.deg2rad(x.angle))+x.x0+1j*x.y0
    a.fill(*xy(z*rot).T,color=red)
a.set_aspect('equal',adjustable='datalim');a.set_title(f'{r.file} · {r.piece_id} và 4 mảnh nhỏ')
a.set_xlabel('mm · xoay hình minh họa 90°')
ax[1].hist([np.log10(P.area[P.guests==0]),np.log10(P.area[P.guests>0])],stacked=True,bins=35,color=[blue,gold],label=['Chưa đặt được','Đặt được'])
ax[1].set(title='Diện tích và kết quả thử',xlabel='log₁₀ diện tích hõm (mm²)',ylabel='Số hõm')
ax[1].legend(loc='upper left',fontsize=9)
savefig('pocket')
f,ax=fig(2)
t=read('scale_control')
for u,c,l in [(t.relative,green,'8 láng giềng'),(t.random_best,red,'8 mẫu ngẫu nhiên')]:
    ax[0].plot(np.sort(u),np.arange(1,len(u)+1)*100/len(u),color=c,label=l)
ax[0].set(xscale='log',xlabel='Sai lệch đỉnh lớn nhất / đường kính',ylabel='Tích lũy (%)',title='Cùng số đỉnh và khác file')
ax[0].axvline(.001,color=blue,ls='--')
ax[0].legend()
t=read('transfer')
ax[1].scatter(t.scale,t.gap,s=6,c=np.where(t.direct_ok,green,red),alpha=.5)
ax[1].set(title='Chuyển độ dời giữa hai mẫu',xlabel='Hệ số tỷ lệ',ylabel='Khe sau chuyển (mm)',ylim=(-.05,2.2))
ax[1].axhline(1,color=blue,ls='--')
savefig('scale')
mat=pd.read_csv('compatibility_matrix.csv',index_col=0)
names=['Dải cong','Lồi khác','Sâu','Nhẹ','Nhiều','Chữ nhật','Thang']
f,a=fig(1,4.7)
a.imshow(mat,cmap='GnBu',vmin=0,vmax=1,aspect='auto');a.grid(False)
a.set_xticks(range(7),names);a.set_yticks(range(7),names)
a.set_title('Tỷ lệ cặp tiết kiệm diện tích so với hai OBB riêng (%)')
for (i,j),x in np.ndenumerate(mat.to_numpy()):a.text(j,i,f'{100*x:.1f}',ha='center',va='center',color='white' if x>.6 else '#122e46')
savefig('matrix')
C=read('clusters')
f,ax=fig(2,2.95)
for i,a in enumerate(ax):
    g=C[(C['count']==3+i)&(C.large_small if i else C.same_type)]
    r=g.nlargest(1,'saving').iloc[0]
    ids=[]
    for j,(pid,ang,x,y) in enumerate(json.loads(r.poses)):
        v=vertices(r.file,pid)
        z=(v-v[0])*np.exp(1j*np.radians(ang))+x+1j*y
        a.fill(*xy(z).T,color=[blue,red,green,gold][j])
        ids.append(pid[5:])
    a.set_title(f'{r.file} · ID {", ".join(ids)}\nMật độ {r.density:.1%} · khe {r.gap:.3f} mm')
    a.set_aspect('equal',adjustable='datalim')
savefig('groups')
file=M.loc[M.delta_pairs.idxmax(),'file']
f,ax=plt.subplots(2,1,figsize=(10,5.9),layout='constrained')
p=load(file)
q=np.array([r['quantity'] for r in p])
n,A,base=solve(p,q,'pairs')
rec,improved=improve(file)
assert rec['sha']==M.set_index('file').loc[file].sha
for a,title,pl,N in zip(ax,['pairs','refine64'],[base,improved],[n,rec['n']]):
    for j,(ids,v) in enumerate(pl):
        a.add_collection(PolyCollection(np.stack([v.real,v.imag],-1),facecolor=plt.cm.tab20(j),edgecolor='#18313f',lw=.3))
    a.set(xlim=(0,6000),ylim=(0,1500),aspect='equal',title=f'{file}   /   {title}      {N} bộ     {N*A/9e6:.2%}')
    a.grid(False)
savefig('layouts')
f,ax=fig(2,3)
z=read('bottlenecks')
ax[0].scatter(z.open_actual/1e6,z.grid_free/1e6,c=np.where(z.box_excess,red,blue),s=9,alpha=.5)
ax[0].set(xlabel='Phần chưa phủ (m²)',ylabel='Ô trống bảo thủ (m²)',title='Lần dừng đầu tiên ở n + 1')
a=ax[1]
b=a.barh(names,F.first_rate*100,color=green)
a.bar_label(b,fmt='%.1f',padding=2);a.set(title='Loại góp mặt trong cụm kẹt đầu (%)',xlim=(0,35))
savefig('blocked')
f,ax=fig(2,3)
v=M.delta_pairs.value_counts().sort_index()
a=ax[0]
a.bar_label(a.bar(v.index,v,color=green),padding=3);a.set(xlabel='Số bộ tăng',ylabel='File',title='refine64 so với pairs',ylim=(0,690))
a=ax[1]
t=read('anytime')
for i,g in t.groupby('file'):
    a.plot(g.budget_s,g.utilization*100,'o-',label=i[4:10],ms=4)
a.set(xscale='log',xticks=[1,5,10,30,60,110],xticklabels=['1','5','10','30','60','110'],ylim=(66,81),xlabel='Ngân sách (giây)',ylabel='Sử dụng (%)',title='Bốn ca chạy theo thời gian')
a.legend(fontsize=7,ncol=2,loc='center')
savefig('budget')
f,ax=plt.subplots(2,1,figsize=(10,5.8),layout='constrained')
for a,name in zip(ax,['equal_hex','many_circles_hybrid']):
    pp=json.loads((Path('synthetic')/(name.split('_hybrid')[0].split('_hex')[0]+'.json')).read_bytes())['pieces']
    rr={m['id']:m.get('radius') for m in pp}
    for item in json.loads((Path('synthetic')/(name+'.layout')).read_bytes())['placements']:
        if 'center' in item:a.add_patch(Circle(item['center'],rr[item['piece_id']],color=green,lw=.2,ec='white'))
        else:a.fill(*np.array(item['vertices']).T,color=red)
    a.set(xlim=(0,6000),ylim=(0,1500),aspect='equal',title=name)
    a.grid(False)
savefig('circles')
