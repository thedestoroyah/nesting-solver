from common import *
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score,average_precision_score
from sklearn.inspection import permutation_importance
def compare():
    B=read('pieces')
    b=B.set_index(['file','piece_id'])
    c=old('pairwise_compatibility')
    c['pair']=c.index
    p=read('poses')
    assert len(p)==6*len(c) and p.valid.min()==1 and p.gap.min()>=1
    save(p.groupby('mode').agg(cases=('valid','size'),valid=('valid','mean'),benefit=('saved',lambda x:(x>1e-6).mean()),density=('density','mean'),mean_us=('time_us','mean'),gap=('gap','median')).reset_index(),'pose_summary')
    best=p.loc[p.groupby('pair').saved.idxmax()].set_index('pair')
    c=c.join(best[['mode','saved','width','height','pocket_use','guest_inside','dx','dy','angle_a','angle_b','density','gap']],rsuffix='_new')
    a,d=[b.loc[list(zip(c.file,c[x]))].reset_index(drop=True) for x in ('piece_a','piece_b')]
    c['ratio']=d.area/a.area
    c['self']=c.piece_a==c.piece_b
    c['same_family']=a.family==d.family
    c['convex_pair']=np.select([a.convex&d.convex,a.convex|d.convex],['VV','VC'],'CC')
    c['size_pair']=np.select([(a['size']>=3)&(d['size']>=3),(a['size']<3)&(d['size']<3)],['LL','SS'],'LS')
    c['family_a']=a.family;c['family_b']=d.family
    c['benefit']=c.saved>1e-6
    c['gain']=c.saved/(a.obb+d.obb)
    c['old_gain']=1-(a.area+d.area)/c.density/(a.obb+d.obb)
    c['ratio_bin']=pd.cut(c.ratio,[0,.1,.25,.5,.75,1])
    c['better']=c.gain>c.old_gain+1e-8
    save(c,'compatibility')
    mirrored=pd.concat([c,c[~c.self].rename(columns={'family_a':'family_b','family_b':'family_a'})])
    mirrored.pivot_table(index='family_a',columns='family_b',values='benefit',aggfunc='mean').to_csv('compatibility_matrix.csv')
    save(pd.concat([c.groupby(key,observed=True).agg(count=('file','size'),benefit=('benefit','mean'),gain_mean=('gain','mean'),density=('density_new','mean'),pocket=('pocket_use','mean'),better=('better','mean')).reset_index().rename(columns={key:'group'}).assign(axis=key) for key in ['convex_pair','size_pair','same_family','self','ratio_bin']]),'pair_groups')
    features=pd.DataFrame(dict(ratio=c.ratio,self_pair=c.self,same=c.same_family,aspect_match=np.minimum(a.aspect,d.aspect)/np.maximum(a.aspect,d.aspect)))
    for col in ['rectangularity','solidity','aspect','vertices','compactness','pockets','depth','min_width','quantity']:
        features[col+'_a']=a[col];features[col+'_b']=d[col]
    split=c.file.isin(old('shape_clusters').query('split=="valid"').file)
    y=c.benefit
    rf=RandomForestClassifier(n_estimators=48,max_depth=10,min_samples_leaf=15,random_state=2026,n_jobs=1)
    rf.fit(features[~split],y[~split])
    score=rf.predict_proba(features[split])[:,1]
    z=permutation_importance(rf,features[split],y[split],n_repeats=3,random_state=2026,scoring='roc_auc')
    save(pd.DataFrame(dict(feature=features.columns,auc_loss=z.importances_mean,sd=z.importances_std)).sort_values('auc_loss',ascending=False),'predictors')
    pred=c.loc[split,['pair','file','benefit']].copy()
    pred['pred']=score
    save(pred,'predictions')
    print('AUC, AP, prevalence',roc_auc_score(y[split],score),average_precision_score(y[split],score),y[split].mean())
    print(read('pair_groups'))
def transfer():
    B=read('pieces')
    C=old('pairwise_compatibility').query('piece_a==piece_b').set_index(['file','piece_a'])
    N=old('shape_neighbors').query('pool=="cross" and not mirror')
    P=[p for f in paths for p in load(f.name)]
    rows=[]
    for row in N.itertuples():
        x,y=B.iloc[row.i],B.iloc[row.j]
        a=tocomplex(P[row.i]['vertices']);b=tocomplex(P[row.j]['vertices'])
        u=a-a.mean();v=np.roll(b-b.mean(),row.shift)
        turn=np.angle(np.vdot(v,u))
        original=C.loc[row.j_file,row.j_piece_id]
        base=C.loc[row.i_file,row.i_piece_id]
        va=zero(a*np.exp(1j*(np.deg2rad(original.angle_a)-turn)))
        vb=zero(a*np.exp(1j*(np.deg2rad(original.angle_b)-turn)))
        # Only adjust the candidate displacement, never the input vertices.
        delta=row.scale*(original.dx+1j*original.dy)
        opt=[]
        for k in [0,.25,.5,1,2,4]:
            off=delta+k*delta/max(abs(delta),1e-8)
            dist=s.Polygon(xy(va)).distance(s.Polygon(xy(vb+off)))
            if k==0:direct=dist
            if dist>=1:opt.append(2*x.area/(np.ptp(np.r_[va,vb+off].real)*np.ptp(np.r_[va,vb+off].imag)))
        rows.append(dict(file=row.i_file,piece_id=row.i_piece_id,source=row.j_file,src_id=row.j_piece_id,scale=row.scale,
                       relative=row.relative,turn=np.rad2deg(turn),gap=direct,direct_ok=direct>=1,repaired=bool(opt),density=max(opt,default=0),fresh=base.density))
    save(rows,'transfer')
if __name__=='__main__':transfer();compare()
