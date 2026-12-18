import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.collections import PolyCollection
from statistics_eda import *
from pairs import rotate
from benchmark import solve,check
import json

blue,teal,orange,dark='#356698','#008678','#d26331','#182f49'
plt.rcParams.update({'font.size':10,'axes.titlesize':12,'axes.titleweight':'bold','axes.titlelocation':'left',
    'text.color':dark,'axes.labelcolor':dark,'xtick.color':dark,'ytick.color':dark,'axes.spines.top':False,
    'axes.spines.right':False,'axes.edgecolor':'#aab8bd','axes.grid':True,'grid.alpha':.22,'axes.axisbelow':True})
Path('figures').mkdir(exist_ok=True)
def finish(name):
    plt.savefig('figures/'+name+'.png',dpi=280,bbox_inches='tight',pad_inches=.18)
    plt.close()
def data(f):return json.loads((Path('../ITHackathon/train')/f).read_bytes())['pieces']
def ecdf(ax,v,label,c):
    ax.step(np.sort(v),np.arange(1,len(v)+1)/len(v),label=label,color=c)
    ax.yaxis.set_major_formatter(PercentFormatter(1,0))
fig,ax=plt.subplots(2,2,figsize=(11,6.4),layout='constrained')
for a,v,t,bins in [(ax[0,0],D.pieces,'Số mảnh mỗi bộ',np.arange(8.5,41)),(ax[0,1],D.A_set/1e6,'Diện tích bộ (m²)',32),(ax[1,0],D.UB,'Cận trên số bộ',np.arange(5.5,46))]:
    a.hist(v,bins=bins,color=blue,edgecolor='white')
    a.axvline(v.median(),color=orange,ls='--',label=f'Trung vị {v.median():.3g}')
    a.legend(frameon=False)
    a.set(title=t,ylabel='Số file')
for x,c,l in [(B,blue,'Loại'),(F,orange,'Bản sao')]:ecdf(ax[1,1],x.area,l,c)
ax[1,1].set(title='Diện tích mảnh (mm², thang log)',xscale='log',ylabel='Tỷ lệ tích lũy')
ax[1,1].legend()
finish('population')

fig,ax=plt.subplots(1,2,figsize=(11,4),layout='constrained')
a=ax[0].scatter(B.area,B.depth,c=B.vertices,s=6,alpha=.45,cmap='viridis')
ax[0].set(xscale='log',xlabel='Diện tích (mm²)',ylabel='Độ sâu (mm)',title='Kích thước và hõm')
fig.colorbar(a,ax=ax[0],label='Đỉnh')
labels=['Diện tích','Số đỉnh','Số lượng','Độ lõm','Đường kính','Độ sâu','Bù khe']
corr=B[['area','vertices','quantity','concavity','diameter','depth','gap_buffer']].corr(method='spearman').values
ax[1].imshow(corr,vmin=-1,vmax=1,cmap='RdBu')
ax[1].grid(False)
ax[1].set(xticks=range(7),yticks=range(7),yticklabels=labels,title='Tương quan Spearman theo loại')
ax[1].set_xticklabels(labels,rotation=36,ha='right')
for (i,j),v in np.ndenumerate(corr):ax[1].text(j,i,f'{v:.2f}',ha='center',va='center',color='white' if abs(v)>.6 else dark,fontsize=8)
finish('correlation')

fig,ax=plt.subplots(2,2,figsize=(11,6.3),layout='constrained')
ax[0,0].hist(B.vertices,bins=np.arange(3.5,98),color=blue)
ax[0,0].set(title='Đỉnh trên đường bao',ylabel='Số loại')
ecdf(ax[0,1],A['angle'],'Góc trong',teal)
ax[0,1].set(title='Góc trong (độ)',xlim=(0,360))
ax[0,1].axvline(180,color=orange,ls='--')
T=S.groupby('tol_mm')
ax[1,0].plot(T.size().index,100*(1-T.vertices.sum()/B.vertices.sum()),'o-',color=blue)
ax[1,0].set(title='Tỷ lệ đỉnh bỏ được (%)',xlabel='Ngưỡng (mm)')
ax[1,1].plot(T.size().index,T.hausdorff_mm.max(),'o-',color=orange,label='Lớn nhất')
ax[1,1].plot(T.size().index,T.hausdorff_mm.mean(),'o-',color=blue,label='Trung bình')
ax[1,1].set(title='Hausdorff rời rạc (mm)',xlabel='Ngưỡng (mm)')
ax[1,1].legend(frameon=False)
finish('geometry')

fig,ax=plt.subplots(3,4,figsize=(12,7.8),layout='constrained')
for k,a in enumerate(ax.flat):
    g=H[H.cluster==k]
    x=g.filter(regex='^fft')
    i=((x-x.mean())**2).sum(axis=1).idxmin()
    b=B.loc[i]
    v=rotate(next(p['vertices'] for p in data(b.file) if p['id']==b.piece_id),b.obb_deg)
    a.fill(*v.T,color=teal if k%2 else blue)
    a.set_aspect('equal',adjustable='datalim')
    a.set_title(f'{k:02}   {b.file}  ·  {b.piece_id}',fontsize=9)
    a.axis('off')
finish('families')

fig,ax=plt.subplots(1,2,figsize=(11,3.9),layout='constrained')
for g,c in zip(['grid90','grid15','grid5','grid1','grid0.5'],[dark,blue,teal,orange,'#954b85']):
    ecdf(ax[0],100*R.loc[R.method==g,'excess'].clip(lower=1e-7),g[4:]+'°',c)
ax[0].set(xscale='log',title='Diện tích vượt OBB (%)',xlabel='Thang log, giá trị sàn 0,00001%')
ax[0].legend(ncol=2,fontsize=8)
ax[1].boxplot([100*B.loc[j,'gap_buffer'] for j in np.array_split(B.area.argsort().to_numpy(),4)],showfliers=False,patch_artist=True,boxprops=dict(facecolor='#aadbd3'))
ax[1].set(title='Diện tích tăng khi nới 0,5 mm (%)',xlabel='Tứ phân vị diện tích từ nhỏ tới lớn')
finish('angles_gap')

fig,ax=plt.subplots(3,1,figsize=(10,8),layout='constrained')
for a,r in zip(ax,[C.loc[C.area_gain.idxmax()],C.query('turned and staggered and density>.8 and hull_overlap>1').nlargest(1,'area_gain').iloc[0],C.query('smaller_in_hull>.9999').nlargest(1,'density').iloc[0]]):
    d={p['id']:p['vertices'] for p in data(r.file)}
    v=rotate(d[r.piece_a],r.angle_a)
    u=rotate(d[r.piece_b],r.angle_b)+[r.dx,r.dy]
    for coords,c in [(v,blue),(u,orange)]:a.fill(*coords.T,color=c)
    a.set_aspect('equal',adjustable='datalim')
    a.set_title(f'{r.file}   ·   {r.piece_a} + {r.piece_b}     |     khe {r.gap:.3f} mm     |     mật độ {r.density_plain:.1%} → {r.density:.1%}',fontsize=10)
    a.set_ylabel('mm')
finish('pairs')

fig,ax=plt.subplots(1,2,figsize=(11,5),layout='constrained')
names=G.mean().sort_values().index
ax[0].boxplot([G[x]*100 for x in names],vert=False,labels=names,showfliers=False,patch_artist=True,boxprops=dict(facecolor='#aadbd3'))
ax[0].set(title='Utilization theo file (%)',xlabel='Ẩn các điểm ngoài râu 1,5 IQR')
delta=(W.pairs-W.fill_OBB).value_counts().sort_index()
bars=ax[1].bar(delta.index,delta,color=[teal if i>0 else blue if i==0 else orange for i in delta.index])
ax[1].bar_label(bars,padding=3)
ax[1].set(title='Ghép cặp so với fill_OBB',xlabel='Chênh lệch số bộ',ylabel='Số file',ylim=(0,520))
finish('results')

fig,ax=plt.subplots(2,1,figsize=(12,6.7),layout='constrained')
file=(W.pairs-W.fill_OBB).idxmax()
p=data(file)
for a,mode in zip(ax,['fill_OBB','pairs']):
    n,area,placed=solve(p,np.array([r['quantity'] for r in p]),mode)
    check(p,n,placed)
    assert n==W.loc[file,mode]
    for i,(_,v) in enumerate(placed):
        a.add_collection(PolyCollection(np.stack([v.real,v.imag],axis=-1),facecolor=plt.cm.tab20(i%20),edgecolor=dark,lw=.35))
    a.set(aspect='equal',xlim=(0,6000),ylim=(0,1500),title=f'{file}    /    {mode}      ·      {n} bộ      ·      {n*area/9e6:.2%}')
    a.set_facecolor('#f4f5f5')
    a.grid(False)
finish('layouts')
